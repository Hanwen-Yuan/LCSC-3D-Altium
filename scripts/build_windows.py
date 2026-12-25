from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
STAGE = BUILD / "iexpress"
DIST = ROOT / "dist"
TARGET = DIST / "LCSC_3D_Altium_GUI.exe"
PACKAGE_FILES = [
    "runtime.zip",
    "web.zip",
    "app.py",
    "run.cmd",
    "npnp-LICENSE.txt",
    "npnp.exe",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "OCCT_LGPL_EXCEPTION.txt",
]


def make_tar(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise RuntimeError(f"Missing directory: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destination, "w:gz") as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                archive.add(path, arcname=path.relative_to(source).as_posix(), recursive=False)


def generate_sed(stage: Path, target: Path, destination: Path) -> None:
    files = "\n".join(f'FILE{index}="{name}"' for index, name in enumerate(PACKAGE_FILES))
    references = "\n".join(f"%FILE{index}%=" for index in range(len(PACKAGE_FILES)))
    content = f"""[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=0
HideExtractAnimation=0
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=%InstallPrompt%
DisplayLicense=%DisplayLicense%
FinishMessage=%FinishMessage%
TargetName=%TargetName%
FriendlyName=%FriendlyName%
AppLaunched=%AppLaunched%
PostInstallCmd=%PostInstallCmd%
AdminQuietInstCmd=%AdminQuietInstCmd%
UserQuietInstCmd=%UserQuietInstCmd%
SourceFiles=SourceFiles
[Strings]
InstallPrompt=
DisplayLicense=
FinishMessage=
TargetName={target}
FriendlyName=LCSC 3D Altium
AppLaunched=cmd.exe /c run.cmd
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
{files}
[SourceFiles]
SourceFiles0={stage}\\
[SourceFiles0]
{references}
"""
    destination.write_text(content, encoding="utf-8")


def stage_package() -> Path:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)
    make_tar(BUILD / "runtime", STAGE / "runtime.zip")
    make_tar(ROOT / "web", STAGE / "web.zip")
    for name in ("app.py", "run.cmd", "npnp.exe", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, STAGE / name)
    shutil.copy2(ROOT / "third_party" / "npnp-LICENSE.txt", STAGE / "npnp-LICENSE.txt")
    shutil.copy2(ROOT / "third_party" / "OCCT_LGPL_EXCEPTION.txt", STAGE / "OCCT_LGPL_EXCEPTION.txt")
    missing = [name for name in PACKAGE_FILES if not (STAGE / name).is_file()]
    if missing:
        raise RuntimeError(f"Missing package files: {missing}")
    sed = BUILD / "package.sed"
    generate_sed(STAGE, TARGET, sed)
    return sed


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the self-contained Windows EXE with IExpress.")
    parser.add_argument("--skip-download", action="store_true", help="Use existing npnp.exe and build/runtime")
    parser.add_argument("--stage-only", action="store_true", help="Create staging files without invoking IExpress")
    args = parser.parse_args()
    if os.name != "nt":
        raise RuntimeError("The EXE build must run on Windows")
    if not args.skip_download:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "prepare_dependencies.py")], check=True)
    for required in (ROOT / "npnp.exe", BUILD / "runtime" / "pythonw.exe"):
        if not required.is_file():
            raise RuntimeError(f"Missing {required}; run scripts/prepare_dependencies.py first")
    DIST.mkdir(parents=True, exist_ok=True)
    sed = stage_package()
    if args.stage_only:
        print(f"Staging complete: {STAGE}")
        return
    iexpress = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "IExpress.exe"
    if not iexpress.is_file():
        raise RuntimeError(f"Windows IExpress was not found: {iexpress}")
    TARGET.unlink(missing_ok=True)
    subprocess.run([str(iexpress), "/N", "/Q", str(sed)], check=True)
    if not TARGET.is_file() or TARGET.stat().st_size < 1_000_000:
        raise RuntimeError("IExpress finished without producing a valid EXE")
    digest = hashlib.sha256(TARGET.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS.txt").write_text(f"{digest}  {TARGET.name}\n", encoding="ascii")
    print(f"Built: {TARGET}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
