"""Build a single-file, double-clickable executable for the current OS.

    python scripts/build.py

Output lands in dist/. Run on each OS you want a build for (the GitHub workflow does this).
"""

from __future__ import annotations

import importlib.util
import platform
import plistlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.1"


def artifact_name() -> str:
    system = {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}.get(
        platform.system(), platform.system())
    machine = platform.machine().lower().replace("x86_64", "x64").replace("amd64", "x64")
    return f"NotCryptography-{system}-{machine}"


def main() -> int:
    import PyInstaller.__main__

    name = artifact_name()
    args = [
        str(ROOT / "notcrypto.py"),
        "--onefile",
        "--console",
        "--name", name,
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        "--noconfirm",
        "--clean",
        "--collect-all", "textual",
        "--collect-submodules", "rich",
        "--collect-submodules", "notcrypto",
    ]
    if sys.platform == "win32":
        args += ["--icon", str(ROOT / "assets" / "icon.ico")]
    if importlib.util.find_spec("_sounddevice_data"):  # bundled PortAudio (macOS/Windows)
        args += ["--collect-all", "_sounddevice_data"]
    PyInstaller.__main__.run(args)

    exe = ROOT / "dist" / (name + (".exe" if sys.platform == "win32" else ""))
    print(f"\nBuilt {exe}\nChecking it works…")
    if subprocess.call([str(exe), "--self-test"]) != 0:
        return 1
    archive = ROOT / "dist" / f"{name}.zip"
    if sys.platform == "darwin":
        app = build_mac_app(exe)
        # ditto keeps the .app bundle (permissions, signature) intact inside the zip
        staging = ROOT / "build" / "zip-staging"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        shutil.copytree(app, staging / app.name, symlinks=True)
        shutil.copy(ROOT / "FRIENDS.md", staging / "HOW TO OPEN.md")
        archive.unlink(missing_ok=True)
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", str(staging), str(archive)],
                       check=True)
    else:
        # Zip it: browsers strip the "executable" permission from bare downloads, zips keep it.
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(exe, exe.name)  # records the file mode, so it stays double-clickable
            z.write(ROOT / "FRIENDS.md", "HOW TO OPEN.md")
    print(f"Packaged {archive}")
    return 0


APPLET = r'''
on run
	do shell script quoted form of my exePath() & " --terminal > /dev/null 2>&1 &"
end run

on open theItems
	repeat with anItem in theItems
		set p to POSIX path of anItem
		if p ends with ".annoyed" then
			set answer to display dialog "This file is encrypted with NC101, would you like to de-encrypt now?" & return & return & (name of (info for anItem)) with title "NC101" buttons {"Not now", "De-encrypt"} default button "De-encrypt" with icon (path to resource "NC101.icns")
			if button returned of answer is "De-encrypt" then
				do shell script quoted form of my exePath() & " --terminal " & quoted form of p & " > /dev/null 2>&1 &"
			end if
		else
			do shell script quoted form of my exePath() & " --lock-in-place " & quoted form of p & " > /dev/null 2>&1 &"
		end if
	end repeat
end open

on exePath()
	return (POSIX path of (path to me)) & "Contents/Resources/NotCryptography"
end exePath
'''


def build_mac_app(exe: Path) -> Path:
    """Wrap the binary in NC101.app: icon, double-click to play, owns .annoyed files."""
    app = ROOT / "dist" / "NC101.app"
    shutil.rmtree(app, ignore_errors=True)
    script = ROOT / "build" / "applet.applescript"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(APPLET)
    subprocess.run(["osacompile", "-o", str(app), str(script)], check=True)
    resources = app / "Contents" / "Resources"
    shutil.copy2(exe, resources / "NotCryptography")
    # osacompile makes a "droplet" (we handle dropped files) whose icon comes from droplet.icns
    # and an Assets.car catalog. Replace both with ours so Finder can't fall back to them.
    for stale in ("applet.icns", "droplet.icns", "Assets.car"):
        (resources / stale).unlink(missing_ok=True)
    shutil.copy2(ROOT / "assets" / "icon.icns", resources / "NC101.icns")
    shutil.copy2(ROOT / "assets" / "icon.icns", resources / "annoyed.icns")
    plist_path = app / "Contents" / "Info.plist"
    info = plistlib.loads(plist_path.read_bytes())
    info.pop("CFBundleIconName", None)  # pointed at the deleted Assets.car
    info.update({
        "CFBundleIconFile": "NC101",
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
    plist_path.write_bytes(plistlib.dumps(info))
    # We changed the bundle, so re-sign it (ad-hoc), or Apple Silicon won't launch it.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    print(f"Built {app}")
    return app


if __name__ == "__main__":
    sys.exit(main())
