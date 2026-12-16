"""Build a single-file, double-clickable executable for the current OS.

    python scripts/build.py

Output lands in dist/. Run on each OS you want a build for (the GitHub workflow does this).
"""

from __future__ import annotations

import importlib.util
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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
    if importlib.util.find_spec("_sounddevice_data"):  # bundled PortAudio (macOS/Windows)
        args += ["--collect-all", "_sounddevice_data"]
    PyInstaller.__main__.run(args)

    exe = ROOT / "dist" / (name + (".exe" if sys.platform == "win32" else ""))
    print(f"\nBuilt {exe}\nChecking it works…")
    if subprocess.call([str(exe), "--self-test"]) != 0:
        return 1
    # Zip it: browsers strip the "executable" permission from bare downloads, zips keep it.
    archive = ROOT / "dist" / f"{name}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(exe, exe.name)  # records the file mode, so it stays double-clickable
        z.write(ROOT / "FRIENDS.md", "HOW TO OPEN.md")
    print(f"Packaged {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
