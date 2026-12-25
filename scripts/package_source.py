from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
TARGET = DIST / "LCSC-3D-Altium-source.zip"
ROOT_FILES = ["app.py", "run.cmd", "README.md", "GITHUB_UPLOAD.md", "LICENSE", "THIRD_PARTY_NOTICES.md", ".gitignore"]
SOURCE_DIRS = ["web", "scripts", "tests", "third_party"]
EXCLUDED_PARTS = {"__pycache__", "test-results", "edge-profile", ".pytest_cache"}


def source_files() -> list[Path]:
    files = [ROOT / name for name in ROOT_FILES]
    for directory in SOURCE_DIRS:
        files.extend(path for path in (ROOT / directory).rglob("*") if path.is_file())
    return sorted(path for path in files if not EXCLUDED_PARTS.intersection(path.parts) and path.suffix != ".pyc")


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    files = source_files()
    missing = [str(path.relative_to(ROOT)) for path in files if not path.is_file()]
    if missing:
        raise RuntimeError(f"Missing source files: {missing}")
    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, Path(ROOT.name) / path.relative_to(ROOT))
    digest = hashlib.sha256(TARGET.read_bytes()).hexdigest()
    sums = DIST / "SHA256SUMS.txt"
    lines = [line for line in sums.read_text(encoding="ascii").splitlines() if TARGET.name not in line] if sums.exists() else []
    lines.append(f"{digest}  {TARGET.name}")
    sums.write_text("\n".join(sorted(lines)) + "\n", encoding="ascii")
    print(f"Packaged {len(files)} files: {TARGET}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
