"""Build a double-clickable NC101 for the current OS (NC101.app on macOS, one file elsewhere).

    python scripts/build.py

Output lands in dist/. Run on each OS you want a build for (the GitHub workflow does this).
"""

from __future__ import annotations

import importlib.util
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "2.2.1"


def artifact_name() -> str:
    system = {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}.get(
        platform.system(), platform.system())
    machine = platform.machine().lower().replace("x86_64", "x64").replace("amd64", "x64")
    return f"NotCryptography-{system}-{machine}"


def pyinstaller_args(name: str, mac: bool) -> list[str]:
    args = [
        str(ROOT / "notcrypto.py"),
        "--windowed",
        "--name", name,
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        "--noconfirm",
        "--clean",
        "--collect-submodules", "notcrypto",
        "--add-data", f"{ROOT / 'assets' / 'icon.png'}{os.pathsep}assets",
        "--add-data", f"{ROOT / 'assets' / 'mascot.png'}{os.pathsep}assets",
        "--add-data", f"{ROOT / 'assets' / 'fonts'}{os.pathsep}assets/fonts",
        "--add-data", f"{ROOT / 'assets' / 'loteria'}{os.pathsep}assets/loteria",
        "--add-data", f"{ROOT / 'assets' / 'music'}{os.pathsep}assets/music",
        "--add-data", f"{ROOT / 'assets' / 'piano'}{os.pathsep}assets/piano",
    ]
    if mac:
        # One folder inside NC101.app starts much faster than a self-unpacking single file.
        args += ["--onedir", "--icon", str(ROOT / "assets" / "icon.icns"),
                 "--osx-bundle-identifier", "com.nc101.app"]
    else:
        args += ["--onefile"]
        if sys.platform == "win32":
            args += ["--icon", str(ROOT / "assets" / "icon.ico")]
    if importlib.util.find_spec("_sounddevice_data"):  # bundled PortAudio (macOS/Windows)
        args += ["--collect-all", "_sounddevice_data"]
    return args


def main() -> int:
    import PyInstaller.__main__

    mac = sys.platform == "darwin"
    name = artifact_name()
    PyInstaller.__main__.run(pyinstaller_args("NC101" if mac else name, mac))
    archive = ROOT / "dist" / f"{name}.zip"
    archive.unlink(missing_ok=True)

    if mac:
        app = finish_mac_app(ROOT / "dist" / "NC101.app")
        exe = app / "Contents" / "MacOS" / "NC101"
    else:
        exe = ROOT / "dist" / (name + (".exe" if sys.platform == "win32" else ""))
    print(f"\nBuilt {exe}\nChecking it works…")
    if subprocess.call([str(exe), "--self-test"]) != 0:
        return 1

    if mac:
        # ditto keeps the .app bundle (permissions, signature) intact inside the zip
        staging = ROOT / "build" / "zip-staging"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        shutil.copytree(app, staging / app.name, symlinks=True)
        shutil.copy(ROOT / "FRIENDS.md", staging / "HOW TO OPEN.md")
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", str(staging), str(archive)],
                       check=True)
    else:
        # Zip it: browsers strip the "executable" permission from bare downloads, zips keep it.
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(exe, exe.name)  # records the file mode, so it stays double-clickable
            z.write(ROOT / "FRIENDS.md", "HOW TO OPEN.md")
    print(f"Packaged {archive}")
    return 0


def finish_mac_app(app: Path) -> Path:
    """Teach NC101.app about .annoyed files (icon, double-click), then re-sign it."""
    resources = app / "Contents" / "Resources"
    shutil.copy2(ROOT / "assets" / "icon.icns", resources / "annoyed.icns")
    plist_path = app / "Contents" / "Info.plist"
    info = plistlib.loads(plist_path.read_bytes())
    info.update({
        "CFBundleIdentifier": "com.nc101.app",
        "CFBundleName": "NC101",
        "CFBundleDisplayName": "NC101",
        "CFBundleShortVersionString": VERSION,
        "UTExportedTypeDeclarations": [{
            "UTTypeIdentifier": "com.nc101.annoyed",
            "UTTypeDescription": "NC101 encrypted file",
            "UTTypeConformsTo": ["public.data"],
            "UTTypeIconFile": "annoyed.icns",
            "UTTypeTagSpecification": {"public.filename-extension": ["annoyed"]},
        }],
        "CFBundleDocumentTypes": [
            {"CFBundleTypeName": "NC101 encrypted file", "CFBundleTypeRole": "Editor",
             "LSHandlerRank": "Owner", "LSItemContentTypes": ["com.nc101.annoyed"],
             "CFBundleTypeIconFile": "annoyed.icns"},
            {"CFBundleTypeName": "Any file", "CFBundleTypeRole": "Viewer",
             "LSHandlerRank": "Alternate", "LSItemContentTypes": ["public.item"]},
        ],
    })
    info["NSHighResolutionCapable"] = True
    plist_path.write_bytes(plistlib.dumps(info))
    # We changed the bundle, so re-sign it (ad-hoc), or Apple Silicon won't launch it.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    print(f"Built {app}")
    return app


if __name__ == "__main__":
    sys.exit(main())
