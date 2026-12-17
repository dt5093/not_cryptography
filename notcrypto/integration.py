"""Hook NC101 into the desktop: right-click "Encrypt with NC101" and .annoyed double-click.

macOS: a Finder Quick Action in ~/Library/Services + LaunchServices registration of NC101.app.
Windows: per-user registry entries (no admin needed).
Installed automatically the first time the packaged app runs from a given location.
"""

from __future__ import annotations

import json
import plistlib
import subprocess
import sys
import uuid
from pathlib import Path

from notcrypto.masterkey import config_dir

MENU_TITLE = "Encrypt with NC101"
LSREGISTER = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/"
              "LaunchServices.framework/Support/lsregister")


def mac_bundle_for(exe: str) -> Path | None:
    p = Path(exe)
    for parent in p.parents:
        if parent.suffix == ".app":
            return parent
    return None


def _shell_quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


def install_mac(exe: str, services_dir: Path | None = None) -> Path:
    services_dir = services_dir or Path.home() / "Library" / "Services"
    wf = services_dir / f"{MENU_TITLE}.workflow" / "Contents"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "Info.plist").write_bytes(plistlib.dumps({
        "NSServices": [{
            "NSMenuItem": {"default": MENU_TITLE},
            "NSMessage": "runWorkflowAsService",
            "NSIconName": "NSActionTemplate",
            "NSSendFileTypes": ["public.item"],
            "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
        }]
    }))
    action = {
        "AMAccepts": {"Container": "List", "Optional": True, "Types": ["com.apple.cocoa.string"]},
        "AMActionVersion": "2.0.3",
        "AMApplication": ["Automator"],
        "AMParameterProperties": {k: {} for k in
                                  ("COMMAND_STRING", "CheckedForUserDefaultShell",
                                   "inputMethod", "shell", "source")},
        "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
        "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
        "ActionName": "Run Shell Script",
        "ActionParameters": {
            "COMMAND_STRING": f'{_shell_quote(exe)} --lock-in-place "$@"',
            "CheckedForUserDefaultShell": True,
            "inputMethod": 1,
            "shell": "/bin/zsh",
            "source": "",
        },
        "BundleIdentifier": "com.apple.RunShellScript",
        "CFBundleVersion": "2.0.3",
        "CanShowSelectedItemsWhenRun": False,
        "CanShowWhenRun": True,
        "Category": ["AMCategoryUtilities"],
        "Class Name": "RunShellScriptAction",
        "InputUUID": str(uuid.uuid4()).upper(),
        "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
        "OutputUUID": str(uuid.uuid4()).upper(),
        "UUID": str(uuid.uuid4()).upper(),
        "UnlocalizedApplications": ["Automator"],
        "isViewVisible": 1,
    }
    (wf / "document.wflow").write_bytes(plistlib.dumps({
        "AMApplicationBuild": "534",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [{"action": action, "isViewVisible": 1}],
        "connectors": {},
        "workflowMetaData": {
            "applicationBundleIDsByPath": {},
            "applicationPaths": [],
            "inputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "outputTypeIdentifier": "com.apple.Automator.nothing",
            "presentationMode": 15,
            "processesInput": False,
            "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
            "serviceProcessesInput": False,
            "systemImageName": "NSActionTemplate",
            "useAutomaticInputType": False,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
        },
    }))
    subprocess.run(["/System/Library/CoreServices/pbs", "-update"], check=False)
    bundle = mac_bundle_for(exe)
    if bundle:
        subprocess.run([LSREGISTER, "-f", str(bundle)], check=False)
    return wf.parent


def install_windows(exe: str, winreg=None, refresh: bool = True) -> None:
    if winreg is None:
        import winreg  # type: ignore[no-redef]

    def put(sub: str, name: str, value: str) -> None:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, sub)
        try:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        finally:
            winreg.CloseKey(key)

    menu = r"Software\Classes\*\shell\NC101.Encrypt"
    put(menu, "MUIVerb", MENU_TITLE)
    put(menu, "Icon", f"{exe},0")
    put(menu + r"\command", "", f'"{exe}" --lock-in-place "%1"')
    put(r"Software\Classes\.annoyed", "", "NC101.Locked")
    put(r"Software\Classes\NC101.Locked", "", "NC101 locked file")
    put(r"Software\Classes\NC101.Locked\DefaultIcon", "", f"{exe},0")
    put(r"Software\Classes\NC101.Locked\shell\open\command", "", f'"{exe}" --open "%1"')
    if refresh:
        import ctypes

        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # type: ignore[attr-defined]


def install() -> str:
    exe = sys.executable
    if sys.platform == "darwin":
        if not mac_bundle_for(exe):
            return "Right-click menu needs the NC101.app version; skipped."
        wf = install_mac(exe)
        return f"Installed {wf.name} and registered NC101.app for .annoyed files."
    if sys.platform == "win32":
        install_windows(exe)
        return "Added 'Encrypt with NC101' to the right-click menu and opened .annoyed files with NC101."
    return "Desktop integration isn't available on this system."


def ensure_installed() -> None:
    """Install once per app location (moving the app re-installs). Never raises."""
    if not getattr(sys, "frozen", False):
        return
    marker = config_dir() / "integration.json"
    try:
        if json.loads(marker.read_text()).get("exe") == sys.executable:
            return
    except (OSError, ValueError):
        pass
    try:
        install()
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps({"exe": sys.executable}))
    except Exception:
        pass
