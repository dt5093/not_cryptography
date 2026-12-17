import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEvent
from PySide6.QtGui import QFileOpenEvent

from notcrypto import app as app_mod
from notcrypto.fileformat import EXTENSION, lock_file
from notcrypto.launcher import self_test

ROOT = Path(__file__).resolve().parents[2]


class FakeWindow:
    instances: list["FakeWindow"] = []

    def __init__(self, start_path=None, **_kw):
        self.start_path = start_path
        self.opened: list[tuple[Path, bool]] = []
        FakeWindow.instances.append(self)

    def show(self):
        pass

    def open_locked_file(self, path, ask):
        self.opened.append((path, ask))


def patch_launch(monkeypatch, answer=True, file_opens=()):
    """Fake the event loop: deliver macOS FileOpen events, then let timers run briefly."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    FakeWindow.instances = []
    asked = []
    monkeypatch.setattr(app_mod.dialogs, "ask_decrypt",
                        lambda parent, name: asked.append(name) or answer)
    monkeypatch.setattr(app_mod.window_mod, "MainWindow", FakeWindow)
    monkeypatch.setattr(app_mod.integration, "ensure_installed", lambda: None)
    monkeypatch.setattr(app_mod.desktop, "notify", lambda *a, **k: None)
    monkeypatch.setattr(app_mod, "LAUNCH_GRACE_MS", 20)

    def fake_loop(app):
        for path in file_opens:
            QApplication.sendEvent(app, QFileOpenEvent(str(path)))
        QTest.qWait(150)
        return 0

    monkeypatch.setattr(app_mod, "run_event_loop", fake_loop)
    return asked


def test_open_declined_makes_no_window(qapp, monkeypatch, tmp_path):
    asked = patch_launch(monkeypatch, answer=False)
    assert app_mod.main(["--open", str(tmp_path / "x.annoyed")]) == 0
    assert asked == ["x.annoyed"] and FakeWindow.instances == []


def test_open_accepted_starts_with_file(qapp, monkeypatch, tmp_path):
    patch_launch(monkeypatch, answer=True)
    target = tmp_path / "x.annoyed"
    assert app_mod.main(["--open", str(target)]) == 0
    assert [w.start_path for w in FakeWindow.instances] == [target]


def test_open_odd_path(qapp, monkeypatch, tmp_path):
    asked = patch_launch(monkeypatch, answer=True)
    target = tmp_path / "it's ü.annoyed"
    app_mod.main(["--open", str(target)])
    assert asked == ["it's ü.annoyed"]
    assert FakeWindow.instances[0].start_path == target


def test_plain_launch_starts_on_terms(qapp, monkeypatch):
    asked = patch_launch(monkeypatch)
    app_mod.main([])
    assert asked == [] and FakeWindow.instances[0].start_path is None


def test_file_open_before_window_is_queued(qapp, tmp_path):
    router = app_mod.FileOpenRouter()
    locked = tmp_path / ("a.txt" + EXTENSION)
    assert router.eventFilter(qapp, QFileOpenEvent(str(locked))) is True
    window = FakeWindow()
    router.attach(window)
    assert window.opened == [(locked, True)]


def test_file_open_after_window_goes_straight_in(qapp, tmp_path):
    router = app_mod.FileOpenRouter()
    window = FakeWindow()
    router.attach(window)
    locked = tmp_path / ("b.txt" + EXTENSION)
    router.handle_file_open(locked)
    assert window.opened == [(locked, True)]


def test_other_events_pass_through(qapp):
    router = app_mod.FileOpenRouter()
    assert router.eventFilter(qapp, QEvent(QEvent.User)) is False


def test_file_open_plain_file_locks_it(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(app_mod.desktop, "notify", lambda *a, **k: None)
    router = app_mod.FileOpenRouter()
    f = tmp_path / "plain.txt"
    f.write_text("hi")
    router.handle_file_open(f)
    assert not f.exists() and Path(str(f) + EXTENSION).exists()


def test_lock_in_place_flag(monkeypatch, tmp_path):
    monkeypatch.setattr(app_mod.desktop, "notify", lambda *a, **k: None)
    monkeypatch.setattr(app_mod.integration, "ensure_installed", lambda: None)
    f = tmp_path / "it's a file.txt"
    f.write_text("x")
    assert app_mod.main(["--lock-in-place", str(f)]) == 0
    assert Path(str(f) + EXTENSION).exists()


def test_self_test_builds_ui(qapp, capsys):
    assert self_test() == 0
    assert "self-test ok" in capsys.readouterr().out


def test_no_textual_left():
    reqs = (ROOT / "requirements.txt").read_text().lower()
    assert "textual" not in reqs
    code = "import sys, notcrypto.app; print('textual' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr


def test_cold_open_with_plain_file_locks_without_a_window(qapp, monkeypatch, tmp_path):
    """Open With NC101 / drop on the icon: lock it and quit, no T&C."""
    monkeypatch.setattr(app_mod.sys, "platform", "darwin")
    f = tmp_path / "plain.txt"
    f.write_text("hi")
    patch_launch(monkeypatch, file_opens=[f])
    assert app_mod.main([]) == 0
    assert not f.exists() and Path(str(f) + EXTENSION).exists()
    assert FakeWindow.instances == []


def test_cold_open_with_annoyed_file_still_opens_the_window(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(app_mod.sys, "platform", "darwin")
    f = tmp_path / "plain.txt"
    f.write_text("hi")
    locked, _ = lock_file(f)
    patch_launch(monkeypatch, file_opens=[locked])
    app_mod.main([])
    assert len(FakeWindow.instances) == 1
    assert FakeWindow.instances[0].opened == [(locked, True)]
