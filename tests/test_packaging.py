from __future__ import annotations

import importlib.util
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


build = load("build_windows", ROOT / "scripts" / "build_windows.py")
dependencies = load("prepare_dependencies", ROOT / "scripts" / "prepare_dependencies.py")


class PackagingTests(unittest.TestCase):
    def test_archives_are_tar_with_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "web"
            source.mkdir()
            (source / "index.html").write_text("ok", encoding="utf-8")
            target = root / "web.zip"
            build.make_tar(source, target)
            self.assertTrue(tarfile.is_tarfile(target))
            with tarfile.open(target) as archive:
                self.assertEqual(archive.getnames(), ["index.html"])

    def test_sed_is_generated_for_current_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stage = root / "portable checkout" / "stage"
            target = root / "dist" / "application.exe"
            sed = root / "package.sed"
            build.generate_sed(stage, target, sed)
            content = sed.read_text(encoding="utf-8")
            self.assertIn(f"SourceFiles0={stage}", content)
            self.assertIn(f"TargetName={target}", content)
            self.assertNotIn("launcher.vbs", content)
            self.assertIn('FILE7="THIRD_PARTY_NOTICES.md"', content)

    def test_dependency_versions_and_hashes_are_pinned(self) -> None:
        self.assertIn("v4.0.0", dependencies.NPNP_URL)
        self.assertIn("3.13.14", dependencies.PYTHON_URL)
        self.assertRegex(dependencies.NPNP_SHA256, r"^[0-9a-f]{64}$")
        self.assertRegex(dependencies.PYTHON_SHA256, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
