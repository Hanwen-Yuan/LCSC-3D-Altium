from __future__ import annotations

import importlib.util
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
SPEC = importlib.util.spec_from_file_location("gui_app", APP_PATH)
app = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(app)

STEP = (
    b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n"
    + b"#1=PRODUCT('TEST','TEST','',());\n" * 12
    + b"ENDSEC;\nEND-ISO-10303-21;\n"
)
PDF = b"%PDF-1.7\n" + b"test\n" * 150 + b"%%EOF\n"


def payload() -> dict:
    return {
        "success": True,
        "result": {
            "title": "RP2040",
            "manufacturer": "Raspberry Pi",
            "description": "Microcontroller",
            "symbolDetail": {"title": "RP2040"},
            "packageDetail": {
                "title": "LQFN-56",
                "dataStr": {"shape": [{"SVGNODE": {"attrs": {
                    "c_etype": "outline3D", "uuid": "76B360A9D4C54384A4E47D7E5AF156DF"
                }}}]},
            },
        },
    }


class GuiAppTests(unittest.TestCase):
    def test_component_info_finds_outline_uuid(self) -> None:
        info = app.component_info(payload(), "C2040")
        self.assertEqual(info["title"], "RP2040")
        self.assertEqual(info["package"], "LQFN-56")
        self.assertEqual(info["model_uuid"], "76b360a9d4c54384a4e47d7e5af156df")
        self.assertTrue(info["has_step"])
        self.assertTrue(info["has_symbol"])

    def test_step_export_keeps_logo_cleanup_mandatory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)

            def fake_run(command, direct=False):
                self.assertIn("model", command)
                self.assertNotIn("--keep-model-logo", command)
                (output / "RP2040.step").write_bytes(STEP)
                return "3D logo removal: ON | removed 1 | kept with logo 0"

            with patch.object(app, "run_command", side_effect=fake_run):
                target, summary = app.export_step("C2040", output)
            self.assertEqual(target.name, "C2040.step")
            self.assertEqual(target.read_bytes(), STEP)
            self.assertIn("removed 1", summary)

    def test_step_export_rejects_remaining_logo(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)

            def fake_run(command, direct=False):
                (output / "RP2040.step").write_bytes(STEP)
                return "Models with logo: RP2040"

            with patch.object(app, "run_command", side_effect=fake_run), self.assertRaises(app.AppError):
                app.export_step("C2040", output)
            self.assertFalse(any(output.iterdir()))

    def test_altium_export_has_no_keep_logo_or_other_library_flag(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            commands = []

            def fake_run(command, direct=False):
                commands.append(command)
                if "altium" in command:
                    (output / "LQFN-56.PcbLib").write_bytes(b"P" * 1024)
                    return "3D logo removal: ON | removed 1 | kept with logo 0"
                return "Library OK"

            with patch.object(app, "run_command", side_effect=fake_run):
                target, _ = app.export_altium("C2040", output, "pcblib")
            self.assertEqual(target.name, "C2040.PcbLib")
            command = commands[0]
            self.assertIn("--pcblib", command)
            self.assertNotIn("--schlib", command)
            self.assertNotIn("--keep-model-logo", command)
            self.assertIn("inspect", commands[-1])

    def test_datasheet_requires_real_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            with patch.object(app, "fetch", return_value=PDF):
                target = app.export_datasheet("C2040", output, "https://example.com/manual.pdf")
            self.assertEqual(target.name, "C2040_Datasheet.pdf")
            self.assertEqual(target.read_bytes(), PDF)
            with patch.object(app, "fetch", return_value=b"<html>not a pdf</html>" * 50), self.assertRaises(app.AppError):
                app.export_datasheet("C2040", output, "https://example.com/not-pdf")

    def test_export_job_rejects_empty_selection(self) -> None:
        app.update_state(running=True, error=None)
        app.export_job("C2040", {})
        self.assertFalse(app.STATE["running"])
        self.assertIn("至少", app.STATE["error"])

    def test_history_only_exposes_known_output_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "C2040"
            directory.mkdir()
            (directory / "C2040.step").write_bytes(STEP)
            (directory / "C2040.PcbLib").write_bytes(b"P" * 512)
            (directory / "notes.txt").write_text("ignore", encoding="utf-8")
            (root / "unsafe").mkdir()
            (root / "unsafe" / "secret.step").write_bytes(STEP)
            with patch.object(app, "OUTPUT_ROOT", root):
                result = app.history()
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["id"], "C2040")
            self.assertEqual({item["kind"] for item in result[0]["files"]}, {"step", "pcblib"})

    def test_http_token_and_static_file_serving(self) -> None:
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        app.Handler.token = "test-token"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with self.assertRaises(urllib.error.HTTPError) as denied:
                urllib.request.urlopen(base + "/api/state", timeout=3)
            self.assertEqual(denied.exception.code, 403)
            with urllib.request.urlopen(base + "/api/state?token=test-token", timeout=3) as response:
                state = json.load(response)
            self.assertIn("running", state)
            with urllib.request.urlopen(base + "/", timeout=3) as response:
                html = response.read().decode("utf-8")
            self.assertIn("3D 模型预览", html)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
