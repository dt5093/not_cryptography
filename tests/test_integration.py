import plistlib
from pathlib import Path

from notcrypto import integration


def test_mac_bundle_detection():
    exe = "/Applications/NC101.app/Contents/MacOS/NC101"
    assert integration.mac_bundle_for(exe) == Path("/Applications/NC101.app")
    assert integration.mac_bundle_for("/usr/local/bin/python3") is None


def test_mac_quick_action_files(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(integration.subprocess, "run", lambda *a, **k: calls.append(a[0]))
    exe = "/Applications/NC101.app/Contents/MacOS/NC101"
    wf = integration.install_mac(exe, services_dir=tmp_path)
    assert wf == tmp_path / "Encrypt with NC101.workflow"
    info = plistlib.loads((wf / "Contents/Info.plist").read_bytes())
    svc = info["NSServices"][0]
    assert svc["NSMenuItem"]["default"] == "Encrypt with NC101"
    assert svc["NSSendFileTypes"] == ["public.item"]
    doc = plistlib.loads((wf / "Contents/document.wflow").read_bytes())
    params = doc["actions"][0]["action"]["ActionParameters"]
    assert params["inputMethod"] == 1  # files arrive as arguments
    assert params["COMMAND_STRING"] == f"'{exe}' --lock-in-place \"$@\""
    assert any("pbs" in c[0] for c in calls)
    assert any("lsregister" in c[0] for c in calls)


def test_mac_install_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(integration.subprocess, "run", lambda *a, **k: None)
    exe = "/Applications/NC101.app/Contents/MacOS/NC101"
    integration.install_mac(exe, services_dir=tmp_path)
    integration.install_mac(exe, services_dir=tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["Encrypt with NC101.workflow"]


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def CreateKey(self, root, sub):
        return (root, sub)

    def SetValueEx(self, key, name, reserved, typ, value):
        self.values[(key[1], name)] = value

    def CloseKey(self, key):
        pass


def test_windows_registry_entries(monkeypatch):
    fake = FakeWinreg()
    exe = r"C:\Users\me\NC101\NotCryptography-Windows-x64.exe"
    integration.install_windows(exe, winreg=fake, refresh=False)
    v = fake.values
    menu = r"Software\Classes\*\shell\NC101.Encrypt"
    assert v[(menu, "MUIVerb")] == "Encrypt with NC101"
    assert v[(menu + r"\command", "")] == f'"{exe}" --lock-in-place "%1"'
    assert v[(r"Software\Classes\.annoyed", "")] == "NC101.Locked"
    assert v[(r"Software\Classes\NC101.Locked\shell\open\command", "")] == f'"{exe}" --open "%1"'
    assert v[(r"Software\Classes\NC101.Locked\DefaultIcon", "")] == f"{exe},0"


def test_ensure_installed_only_when_packaged(monkeypatch):
    called = []
    monkeypatch.setattr(integration, "install", lambda: called.append(1) or "ok")
    monkeypatch.setattr(integration.sys, "frozen", False, raising=False)
    integration.ensure_installed()
    assert called == []


def test_ensure_installed_once_per_location(monkeypatch):
    called = []
    monkeypatch.setattr(integration, "install", lambda: called.append(1) or "ok")
    monkeypatch.setattr(integration.sys, "frozen", True, raising=False)
    monkeypatch.setattr(integration.sys, "executable", "/Applications/NC101.app/Contents/MacOS/NC101")
    integration.ensure_installed()
    integration.ensure_installed()
    assert called == [1]


def test_mac_quick_action_uses_app_binary(tmp_path, monkeypatch):
    """The Qt app's binary lives in Contents/MacOS; the right-click menu must run that one."""
    calls = []
    monkeypatch.setattr(integration.subprocess, "run", lambda *a, **k: calls.append(a[0]))
    monkeypatch.setattr(integration.sys, "platform", "darwin")
    monkeypatch.setattr(integration.sys, "executable", "/Applications/NC101.app/Contents/MacOS/NC101")
    monkeypatch.setattr(integration.Path, "home", lambda: tmp_path)
    integration.install()
    wf = tmp_path / "Library" / "Services" / "Encrypt with NC101.workflow"
    doc = plistlib.loads((wf / "Contents/document.wflow").read_bytes())
    command = doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
    assert command.startswith("'/Applications/NC101.app/Contents/MacOS/NC101' --lock-in-place")
    assert any(Path(c[-1]) == Path("/Applications/NC101.app") for c in calls if "lsregister" in c[0])
