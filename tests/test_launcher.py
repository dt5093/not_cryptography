import io

from notcrypto import launcher
from notcrypto.app import main


def test_self_test_passes(capsys):
    assert launcher.self_test() == 0
    assert "self-test ok" in capsys.readouterr().out


def test_main_self_test_flag(capsys):
    assert main(["--self-test"]) == 0


class FakeTTY(io.StringIO):
    def isatty(self):
        return True


def test_resize_sends_xterm_sequence(monkeypatch):
    out = FakeTTY()
    monkeypatch.setattr(launcher.sys, "platform", "darwin")
    launcher.request_terminal_size(110, 48, stream=out, settle=0)
    assert out.getvalue() == "\x1b[8;48;110t"


def test_resize_skips_non_tty(monkeypatch):
    out = io.StringIO()
    monkeypatch.setattr(launcher.sys, "platform", "linux")
    launcher.request_terminal_size(110, 48, stream=out, settle=0)
    assert out.getvalue() == ""


def test_resize_on_windows_uses_mode(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setattr(launcher.os, "system", lambda cmd: calls.append(cmd) or 0)
    launcher.request_terminal_size(110, 48, stream=FakeTTY(), settle=0)
    assert calls == ["mode con: cols=110 lines=48"]
