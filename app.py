from __future__ import annotations

import gzip
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

APP_TITLE = "LCSC 3D & Altium"
NPNP_PROJECT = "https://github.com/kurveno/npnp"
API_URL = "https://easyeda.com/api/products/{}/components?version=6.4.19.5"
LCSC_PAGE = "https://www.lcsc.com/product-detail/{}.html"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LCSC2AD/3.0",
    "Accept": "application/json, text/html, application/pdf, application/octet-stream, */*;q=0.8",
    "Accept-Encoding": "identity",
    "Referer": "https://easyeda.com/",
}
LCSC_HEADERS = dict(HEADERS, **{"User-Agent": "npnp/4.0.0 (+https://github.com/kurveno/npnp)"})
DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
ENGINE = ROOT / "npnp.exe"
OUTPUT_ROOT = Path.home() / "LCSC2AD_Output"
ID_PATTERN = re.compile(r"C\d+$")


class AppError(RuntimeError):
    pass


class NoModelError(AppError):
    pass


def open_network(request: urllib.request.Request, timeout: int):
    try:
        return DIRECT_OPENER.open(request, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError):
        return urllib.request.urlopen(request, timeout=timeout)


def fetch(url: str, timeout: int = 60, retries: int = 3, headers: dict[str, str] | None = None) -> bytes:
    request = urllib.request.Request(url, headers=headers or HEADERS)
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with open_network(request, timeout) as response:
                data = response.read()
                if "gzip" in response.headers.get("Content-Encoding", "").lower() or data.startswith(b"\x1f\x8b"):
                    data = gzip.decompress(data)
                return data
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(0.5 * (attempt + 1))
    raise AppError(f"网络下载失败：{last_error}")


def walk(node: Any):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)
    elif isinstance(node, str) and "SVGNODE" in node and "{" in node:
        try:
            yield from walk(json.loads(node[node.index("{"):]))
        except (ValueError, json.JSONDecodeError):
            return


def component_info(payload: dict[str, Any], lcsc_id: str) -> dict[str, Any]:
    if not payload.get("success") or not isinstance(payload.get("result"), dict):
        raise AppError(f"未找到 {lcsc_id}，请检查立创编号。")
    result = payload["result"]
    package = result.get("packageDetail") or {}
    data_str = package.get("dataStr") or {}
    model_uuid = None
    for node in walk(data_str.get("shape") or []):
        attrs = node.get("attrs")
        if not isinstance(attrs, dict):
            continue
        uuid = attrs.get("uuid")
        if isinstance(uuid, str) and re.fullmatch(r"[0-9a-fA-F]{32}", uuid) and str(attrs.get("c_etype") or "").lower() == "outline3d":
            model_uuid = uuid.lower()
            break
    return {
        "id": lcsc_id,
        "title": str(result.get("title") or lcsc_id),
        "package": str(package.get("title") or "未知封装"),
        "manufacturer": str(result.get("manufacturer") or result.get("brand") or "—"),
        "description": str(result.get("description") or "—"),
        "model_uuid": model_uuid,
        "has_step": model_uuid is not None,
        "has_symbol": bool(result.get("dataStr") or result.get("symbolDetail") or result.get("symbol")),
    }


def validate_step(data: bytes) -> None:
    if len(data) < 256 or b"ISO-10303-21" not in data[:16384].upper() or b"END-ISO-10303-21" not in data[-16384:].upper():
        raise AppError("STEP 文件无效或不完整。")


def logo_remains(output: str) -> bool:
    return any(line.strip().startswith("Models with logo:") for line in output.splitlines())


def logo_summary(output: str) -> str | None:
    for line in output.splitlines():
        if "3D logo removal:" in line:
            return line.strip()
    return None


class DirectConnectHandler(socketserver.BaseRequestHandler):
    @staticmethod
    def relay(source: socket.socket, destination: socket.socket) -> None:
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                destination.sendall(data)
        except OSError:
            pass
        finally:
            try:
                destination.shutdown(socket.SHUT_WR)
            except OSError:
                pass

    def handle(self) -> None:
        request = self.request
        request.settimeout(30)
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 16384:
            chunk = request.recv(4096)
            if not chunk:
                return
            data += chunk
        try:
            method, target, _ = data.split(b"\r\n", 1)[0].decode("ascii").split(" ", 2)
            host, port = target.rsplit(":", 1)
            if method.upper() != "CONNECT":
                raise ValueError("only CONNECT")
            remote = socket.create_connection((host.strip("[]"), int(port)), timeout=20)
        except (ValueError, OSError, UnicodeError):
            request.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
            return
        request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        request.settimeout(None)
        remote.settimeout(None)
        forward = threading.Thread(target=self.relay, args=(request, remote), daemon=True)
        forward.start()
        self.relay(remote, request)
        forward.join(timeout=5)
        remote.close()


class DirectProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def run_command(command: list[str], direct: bool = False) -> str:
    environment = os.environ.copy()
    server = None
    server_thread = None
    if direct:
        server = DirectProxyServer(("127.0.0.1", 0), DirectConnectHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        proxy = f"http://127.0.0.1:{server.server_address[1]}"
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
            environment[name] = proxy
        environment["NO_PROXY"] = ""
        environment["no_proxy"] = ""
    try:
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
        )
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if server_thread is not None:
            server_thread.join(timeout=2)
    if result.returncode != 0:
        tail = "\n".join((result.stdout or "").splitlines()[-20:])
        raise AppError(f"转换器执行失败：\n{tail}")
    return result.stdout or ""


def run_with_fallback(command: list[str]) -> str:
    try:
        return run_command(command)
    except AppError:
        return run_command(command, direct=True)


def changed_files(output_dir: Path, before: dict[Path, tuple[int, int]], extension: str) -> list[Path]:
    after = {
        path: (path.stat().st_mtime_ns, path.stat().st_size)
        for path in output_dir.iterdir()
        if path.is_file() and path.suffix.lower() == extension
    }
    return [path for path, state in after.items() if before.get(path) != state]


def snapshot(output_dir: Path, extension: str) -> dict[Path, tuple[int, int]]:
    return {
        path: (path.stat().st_mtime_ns, path.stat().st_size)
        for path in output_dir.iterdir()
        if path.is_file() and path.suffix.lower() == extension
    }


def export_step(lcsc_id: str, output_dir: Path) -> tuple[Path, str]:
    before = snapshot(output_dir, ".step")
    output = run_with_fallback([str(ENGINE), "model", lcsc_id, "-o", str(output_dir), "--force"])
    changed = changed_files(output_dir, before, ".step")
    if len(changed) != 1:
        raise AppError("没有生成可识别的 STEP 文件。")
    generated = changed[0]
    if logo_remains(output):
        generated.unlink(missing_ok=True)
        raise AppError("STEP 图标无法安全去除，未保存带图标的模型。")
    validate_step(generated.read_bytes())
    target = output_dir / f"{lcsc_id}.step"
    if generated != target:
        os.replace(generated, target)
    return target, logo_summary(output) or "3D logo removal: ON"


def export_altium(lcsc_id: str, output_dir: Path, kind: str) -> tuple[Path, str]:
    extension = ".pcblib" if kind == "pcblib" else ".schlib"
    before = snapshot(output_dir, extension)
    command = [
        str(ENGINE), "altium", lcsc_id, "-o", str(output_dir), "--name", lcsc_id,
        "--pcblib" if kind == "pcblib" else "--schlib", "--force",
    ]
    output = run_with_fallback(command)
    changed = changed_files(output_dir, before, extension)
    if len(changed) != 1:
        raise AppError(f"没有生成可识别的 {extension[1:].upper()} 文件。")
    generated = changed[0]
    if logo_remains(output):
        generated.unlink(missing_ok=True)
        raise AppError("内嵌 STEP 图标无法安全去除，未保留带图标的封装。")
    target = output_dir / f"{lcsc_id}.{'PcbLib' if kind == 'pcblib' else 'SchLib'}"
    if generated != target:
        os.replace(generated, target)
    if target.stat().st_size < 512:
        raise AppError(f"{target.name} 文件无效。")
    run_command([str(ENGINE), "library", "inspect", str(target)])
    return target, logo_summary(output) or "3D logo removal: ON"


def product_metadata(lcsc_id: str) -> dict[str, Any]:
    html = fetch(LCSC_PAGE.format(lcsc_id), timeout=35, retries=2, headers=LCSC_HEADERS).decode("utf-8", "replace")
    scripts = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", html, re.I | re.S)
    for script in scripts:
        try:
            value = json.loads(script.strip())
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict) or value.get("sku") != lcsc_id:
            continue
        subject = value.get("subjectOf") or {}
        brand = value.get("brand") or {}
        return {
            "datasheet_url": subject.get("url") if isinstance(subject, dict) else None,
            "manufacturer": brand.get("name") if isinstance(brand, dict) else str(brand or "—"),
            "description": value.get("description") or "—",
            "category": value.get("category") or "—",
        }
    return {"datasheet_url": None}


def export_datasheet(lcsc_id: str, output_dir: Path, datasheet_url: str | None) -> Path:
    if not datasheet_url:
        metadata = product_metadata(lcsc_id)
        datasheet_url = metadata.get("datasheet_url")
    if not datasheet_url or not str(datasheet_url).startswith("https://"):
        raise AppError("立创没有提供该器件的数据手册 PDF。")
    data = fetch(str(datasheet_url), timeout=90)
    if len(data) < 512 or b"%PDF-" not in data[:1024]:
        raise AppError("数据手册下载结果不是有效 PDF。")
    target = output_dir / f"{lcsc_id}_Datasheet.pdf"
    partial = target.with_suffix(".pdf.part")
    try:
        partial.write_bytes(data)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return target


STATE_LOCK = threading.Lock()
STATE: dict[str, Any] = {
    "running": False, "progress": 0, "message": "等待搜索与导出", "error": None,
    "id": None, "files": [], "warnings": [],
}


def update_state(**values: Any) -> None:
    with STATE_LOCK:
        STATE.update(values)


def file_record(path: Path, kind: str) -> dict[str, Any]:
    return {"kind": kind, "name": path.name, "size": path.stat().st_size}


def export_job(lcsc_id: str, options: dict[str, bool]) -> None:
    files: list[dict[str, Any]] = []
    warnings: list[str] = []
    try:
        selected = [name for name in ("step", "pcblib", "schlib", "datasheet") if options.get(name)]
        if not selected:
            raise AppError("请至少勾选一个导出项目。")
        update_state(message="读取器件数据……", progress=5)
        output_dir = OUTPUT_ROOT / lcsc_id
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = json.loads(fetch(API_URL.format(lcsc_id)).decode("utf-8-sig"))
        info = component_info(payload, lcsc_id)
        completed = 0

        def progress(message: str) -> None:
            update_state(message=message, progress=10 + int(85 * completed / len(selected)))

        if options.get("step"):
            progress("下载并去除 STEP 图标……")
            if not info["has_step"]:
                warnings.append("该器件没有官方 STEP，已跳过。")
            else:
                path, summary = export_step(lcsc_id, output_dir)
                files.append(file_record(path, "step"))
                update_state(message=summary)
            completed += 1
        if options.get("pcblib"):
            progress("生成并检查 PCB 封装……")
            path, _ = export_altium(lcsc_id, output_dir, "pcblib")
            files.append(file_record(path, "pcblib"))
            completed += 1
        if options.get("schlib"):
            progress("生成并检查原理图库……")
            path, _ = export_altium(lcsc_id, output_dir, "schlib")
            files.append(file_record(path, "schlib"))
            completed += 1
        if options.get("datasheet"):
            progress("下载官方数据手册……")
            path = export_datasheet(lcsc_id, output_dir, None)
            files.append(file_record(path, "datasheet"))
            completed += 1
        update_state(running=False, progress=100, message=f"导出完成，共 {len(files)} 个文件", error=None, files=files, warnings=warnings)
    except Exception as exc:
        update_state(running=False, progress=0, message="导出失败", error=str(exc), files=files, warnings=warnings)


def history() -> list[dict[str, Any]]:
    items = []
    if not OUTPUT_ROOT.is_dir():
        return items
    kinds = {".step": "step", ".pcblib": "pcblib", ".schlib": "schlib", ".pdf": "datasheet"}
    for directory in OUTPUT_ROOT.iterdir():
        if not directory.is_dir() or not ID_PATTERN.fullmatch(directory.name):
            continue
        files = [file_record(path, kinds[path.suffix.lower()]) for path in directory.iterdir() if path.is_file() and path.suffix.lower() in kinds]
        if files:
            items.append({"id": directory.name, "modified": directory.stat().st_mtime, "files": files})
    return sorted(items, key=lambda item: item["modified"], reverse=True)[:20]


class Handler(BaseHTTPRequestHandler):
    token = ""
    server_instance: ThreadingHTTPServer | None = None

    def log_message(self, format: str, *args: Any) -> None:
        return

    def authorized(self, query: dict[str, list[str]]) -> bool:
        return secrets.compare_digest((query.get("token") or [""])[0], self.token)

    def send_json(self, value: Any, status: int = 200) -> None:
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_bytes(self, data: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 65536:
            raise AppError("请求内容无效。")
        value = json.loads(self.rfile.read(length))
        if not isinstance(value, dict):
            raise AppError("请求内容无效。")
        return value

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        path = parsed.path
        try:
            if path.startswith("/api/") and not self.authorized(query):
                self.send_json({"error": "无权访问"}, 403)
                return
            if path == "/api/state":
                with STATE_LOCK:
                    self.send_json(dict(STATE))
                return
            if path == "/api/history":
                self.send_json({"items": history()})
                return
            if path == "/api/search":
                lcsc_id = (query.get("id") or [""])[0].strip().upper()
                if not ID_PATTERN.fullmatch(lcsc_id):
                    raise AppError("请输入 C 加数字的立创编号，例如 C2040。")
                payload = json.loads(fetch(API_URL.format(lcsc_id)).decode("utf-8-sig"))
                info = component_info(payload, lcsc_id)
                try:
                    metadata = product_metadata(lcsc_id)
                    info["has_datasheet"] = bool(metadata.get("datasheet_url"))
                    if metadata.get("manufacturer") and info["manufacturer"] == "—":
                        info["manufacturer"] = metadata["manufacturer"]
                    if metadata.get("description") and info["description"] == "—":
                        info["description"] = metadata["description"]
                except Exception:
                    info["has_datasheet"] = None
                info.pop("model_uuid", None)
                self.send_json(info)
                return
            if path.startswith("/api/step/"):
                lcsc_id = path.rsplit("/", 1)[-1]
                if not ID_PATTERN.fullmatch(lcsc_id):
                    raise AppError("编号无效。")
                target = OUTPUT_ROOT / lcsc_id / f"{lcsc_id}.step"
                if not target.is_file():
                    raise AppError("STEP 文件不存在，请先导出。")
                self.send_bytes(target.read_bytes(), "application/octet-stream")
                return
            self.serve_static(path)
        except Exception as exc:
            self.send_json({"error": str(exc)}, 400)

    def serve_static(self, request_path: str) -> None:
        relative = urllib.parse.unquote(request_path).lstrip("/") or "index.html"
        target = (WEB_ROOT / relative).resolve()
        if WEB_ROOT.resolve() not in target.parents or not target.is_file():
            self.send_error(404)
            return
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix == ".wasm":
            content_type = "application/wasm"
        self.send_bytes(target.read_bytes(), content_type)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if not self.authorized(query):
            self.send_json({"error": "无权访问"}, 403)
            return
        try:
            value = self.read_json()
            if parsed.path == "/api/export":
                lcsc_id = str(value.get("id") or "").strip().upper()
                options = value.get("options") or {}
                if not ID_PATTERN.fullmatch(lcsc_id):
                    raise AppError("编号无效。")
                if not any(options.get(name) for name in ("step", "pcblib", "schlib", "datasheet")):
                    raise AppError("请至少勾选一个导出项目。")
                with STATE_LOCK:
                    if STATE["running"]:
                        raise AppError("已有导出任务正在进行。")
                    STATE.update(running=True, progress=0, message="准备导出……", error=None, id=lcsc_id, files=[], warnings=[])
                thread = threading.Thread(target=export_job, args=(lcsc_id, options), daemon=True)
                thread.start()
                self.send_json({"ok": True})
                return
            if parsed.path == "/api/open":
                lcsc_id = str(value.get("id") or "").strip().upper()
                target = OUTPUT_ROOT / lcsc_id
                if not ID_PATTERN.fullmatch(lcsc_id) or not target.is_dir():
                    raise AppError("输出目录不存在。")
                os.startfile(str(target))
                self.send_json({"ok": True})
                return
            if parsed.path == "/api/shutdown":
                self.send_json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            self.send_json({"error": "未知请求"}, 404)
        except Exception as exc:
            self.send_json({"error": str(exc)}, 400)


def edge_path() -> Path | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    return next((path for path in candidates if path.is_file()), None)


def main() -> None:
    if not ENGINE.is_file():
        raise AppError("内置 npnp 转换器缺失。")
    port = int(os.environ.get("LCSC2AD_PORT", "0"))
    Handler.token = os.environ.get("LCSC2AD_TOKEN") or secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    Handler.server_instance = server
    url = f"http://127.0.0.1:{server.server_address[1]}/?token={Handler.token}"
    local_data = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "LCSC2AD"
    local_data.mkdir(parents=True, exist_ok=True)
    status_path = Path(os.environ["LCSC2AD_STATUS_FILE"]) if os.environ.get("LCSC2AD_STATUS_FILE") else local_data / "running.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status_path.write_text(json.dumps({"url": url, "pid": os.getpid()}), encoding="utf-8")
    edge = edge_path()
    browser_process = None
    if not os.environ.get("LCSC2AD_NO_BROWSER"):
        if edge:
            profile = local_data / "EdgeProfileApp"
            profile.mkdir(parents=True, exist_ok=True)
            browser_process = subprocess.Popen([
                str(edge), f"--app={url}", f"--user-data-dir={profile}", "--no-first-run",
                "--no-default-browser-check", "--start-maximized",
                "--disable-features=msEdgeMouseGestureDefaultEnabled,msEdgeMouseGestureSupported",
            ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(url)
    if browser_process is not None:
        def watch_browser() -> None:
            browser_process.wait()
            server.shutdown()
        threading.Thread(target=watch_browser, daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        try:
            if status_path.is_file() and json.loads(status_path.read_text(encoding="utf-8")).get("pid") == os.getpid():
                status_path.unlink(missing_ok=True)
        except (OSError, ValueError, json.JSONDecodeError):
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, str(exc), APP_TITLE, 0x10)
        else:
            print(exc)
