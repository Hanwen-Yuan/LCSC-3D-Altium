from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "downloads"
RUNTIME = ROOT / "build" / "runtime"
NPNP_URL = "https://github.com/kurveno/npnp/releases/download/v4.0.0/npnp-v4.0.0-windows-x86_64.zip"
NPNP_SHA256 = "34bfcc12e1ce619ba45c38430da2835ffd6414c6a2b06395fa79a8931b427524"
PYTHON_URL = "https://www.python.org/ftp/python/3.13.14/python-3.13.14-embed-amd64.zip"
PYTHON_SHA256 = "90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907"
HEADERS = {"User-Agent": "LCSC-3D-Altium-build/1.0"}
DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, destination: Path, expected_sha256: str) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and file_sha256(destination) == expected_sha256:
        print(f"Using cached {destination.name}")
        return destination
    request = urllib.request.Request(url, headers=HEADERS)
    partial = destination.with_suffix(destination.suffix + ".part")
    errors: list[str] = []
    for label, opener in (("direct", DIRECT_OPENER.open), ("system proxy", urllib.request.urlopen)):
        try:
            print(f"Downloading {destination.name} ({label})")
            with opener(request, timeout=90) as response, partial.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual = file_sha256(partial)
            if actual != expected_sha256:
                raise RuntimeError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual}")
            os.replace(partial, destination)
            return destination
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as exc:
            errors.append(f"{label}: {exc}")
            partial.unlink(missing_ok=True)
    raise RuntimeError(f"Unable to download {url}\n" + "\n".join(errors))


def safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    for member in archive.infolist():
        target = (destination / member.filename).resolve()
        if target != root and root not in target.parents:
            raise RuntimeError(f"Unsafe archive path: {member.filename}")
        if member.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)


def copy_member(archive: zipfile.ZipFile, destination: Path, expected_name: str) -> None:
    matches = [item for item in archive.infolist() if Path(item.filename).name.lower() == expected_name.lower()]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {expected_name} in archive, found {len(matches)}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(matches[0]) as source, destination.open("wb") as output:
        shutil.copyfileobj(source, output)


def prepare_npnp() -> None:
    archive_path = download(NPNP_URL, CACHE / Path(NPNP_URL).name, NPNP_SHA256)
    with zipfile.ZipFile(archive_path) as archive:
        copy_member(archive, ROOT / "npnp.exe", "npnp.exe")
        licenses = [item for item in archive.infolist() if Path(item.filename).name.lower() in {"license", "license.txt", "npnp-license.txt"}]
        if len(licenses) != 1:
            raise RuntimeError(f"Expected one npnp license in archive, found {len(licenses)}")
        destination = ROOT / "third_party" / "npnp-LICENSE.txt"
        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(licenses[0]) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output)
    print("Prepared npnp 4.0.0")


def prepare_python() -> None:
    archive_path = download(PYTHON_URL, CACHE / Path(PYTHON_URL).name, PYTHON_SHA256)
    with zipfile.ZipFile(archive_path) as archive:
        safe_extract(archive, RUNTIME)
    if not (RUNTIME / "pythonw.exe").is_file():
        raise RuntimeError("The Python archive did not contain pythonw.exe")
    print("Prepared Python 3.13.14 embeddable runtime")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download pinned, checksum-verified build dependencies.")
    parser.add_argument("--npnp-only", action="store_true", help="Prepare only npnp for source development")
    args = parser.parse_args()
    prepare_npnp()
    if not args.npnp_only:
        prepare_python()


if __name__ == "__main__":
    main()
