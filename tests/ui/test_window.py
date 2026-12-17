from pathlib import Path

from PySide6.QtWidgets import QLabel

from notcrypto.fileformat import lock_file

from .helpers import agree, get_to_home, make_window, stub_games


def locked(tmp_path, name="a.txt", text="secret") -> Path:
    f = tmp_path / name
    f.write_text(text)
    out, _ = lock_file(f)
    f.unlink()
    return out


def g_message(w):
    return w.page("gauntlet").findChild(QLabel, "g-message").text()


def test_starts_on_terms_then_download_then_home(qtbot):
    w = make_window(qtbot)
    assert w.stack.currentWidget() is w.page("terms")
    agree(qtbot, w)
    assert w.stack.currentWidget() is w.page("download")
    qtbot.waitUntil(lambda: w.stack.currentWidget() is w.page("home"), timeout=5000)


def test_start_path_goes_to_gauntlet_after_download(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None])
    path = locked(tmp_path)
    w = make_window(qtbot, start_path=path)
    agree(qtbot, w)
    g = w.page("gauntlet")
    qtbot.waitUntil(lambda: w.stack.currentWidget() is g and g.current_game is not None,
                    timeout=5000)
    assert g.path == path


def test_gauntlet_win_all_restores_file_and_removes_annoyed(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [True] * 5)
    path = locked(tmp_path)
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_locked_file(path, ask=False)
    qtbot.waitUntil(lambda: (tmp_path / "a.txt").exists() and not path.exists(), timeout=10000)
    assert (tmp_path / "a.txt").read_text() == "secret"
    qtbot.waitUntil(lambda: "UNLOCKED" in g_message(w), timeout=5000)
    assert not w.page("gauntlet").running


def test_gauntlet_fail_goes_back(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [True, True, False, None])
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_locked_file(locked(tmp_path), ask=False)
    g = w.page("gauntlet")
    qtbot.waitUntil(lambda: g.failures == 1 and g.current_game is not None, timeout=10000)
    assert g.gauntlet.index == 1
    assert g.current_game.progress_label == "Game 2/5"


def test_second_file_while_running_is_refused(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None])
    first = locked(tmp_path, "a.txt")
    second = locked(tmp_path, "b.txt")
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_locked_file(first, ask=False)
    g = w.page("gauntlet")
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=5000)
    w.open_locked_file(second, ask=False)
    assert "Finish unlocking a.txt.annoyed first" in g_message(w)
    assert g.path == first


def test_declining_the_popup_does_nothing(qtbot, monkeypatch, tmp_path):
    from notcrypto.ui import window as window_mod
    monkeypatch.setattr(window_mod, "ask_decrypt", lambda parent, name: False)
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_locked_file(locked(tmp_path), ask=True)
    assert w.stack.currentWidget() is w.page("home")
    assert not w.page("gauntlet").running


def test_back_buttons_return_home(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.page("home").lock.click()
    assert w.stack.currentWidget() is w.page("lock")
    w.page("lock").back_button.click()
    assert w.stack.currentWidget() is w.page("home")


def test_minimum_and_default_size(qtbot):
    w = make_window(qtbot)
    assert (w.minimumWidth(), w.minimumHeight()) == (900, 680)
    assert (w.width(), w.height()) == (1100, 800)


def test_title_and_icon(qtbot):
    w = make_window(qtbot)
    assert w.windowTitle() == "NC101"
    assert not w.windowIcon().isNull()


def _broken_annoyed(tmp_path) -> Path:
    bad = tmp_path / "broken.txt.annoyed"
    bad.write_bytes(b"this was never an NC101 file")
    return bad


def test_broken_start_path_is_rejected_before_the_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None])
    w = make_window(qtbot, start_path=_broken_annoyed(tmp_path))
    agree(qtbot, w)
    unlock = w.page("unlock")
    qtbot.waitUntil(lambda: w.stack.currentWidget() is unlock and
                    "Checking" not in unlock.message.text(), timeout=5000)
    assert not w.page("gauntlet").running
    assert unlock.message.text()


def test_broken_double_clicked_file_is_rejected_before_the_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None])
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_locked_file(_broken_annoyed(tmp_path), ask=False)
    unlock = w.page("unlock")
    qtbot.waitUntil(lambda: w.stack.currentWidget() is unlock and
                    "Checking" not in unlock.message.text(), timeout=5000)
    assert not w.page("gauntlet").running
