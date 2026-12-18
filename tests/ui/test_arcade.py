"""Playing one game for fun, behind the master key."""

import pytest
from PySide6.QtCore import Qt

from notcrypto import audio
from notcrypto.fileformat import lock_in_place
from notcrypto.masterkey import load_fingerprint, set_master_key
from notcrypto.ui import games

from .helpers import agree, get_to_home, make_window, stub_games
from .test_look import check_text_fits, themed  # noqa: F401

KEY = "hunter22"


def at(w, name):
    return w.stack.currentWidget() is w.page(name)


def open_box(qtbot, w):
    with qtbot.waitActive(w):           # the test screen doesn't hand focus back after a popup
        w.activateWindow()
    qtbot.keyClick(w, Qt.Key_D, Qt.ControlModifier)
    qtbot.waitUntil(lambda: w.master_dialog is not None and w.master_dialog.isVisible())
    return w.master_dialog


def get_to_picker(qtbot, w):
    d = open_box(qtbot, w)
    d.key.setText(KEY)
    d.play.click()
    qtbot.waitUntil(lambda: at(w, "arcade"), timeout=5000)
    assert not d.isVisible()
    return w.page("arcade")


@pytest.fixture
def home(qtbot, monkeypatch):
    set_master_key(KEY)
    stub_games(monkeypatch, [None] * 9)
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    return w


def test_the_key_alone_opens_the_picker_with_all_six_games(qtbot, home):
    page = get_to_picker(qtbot, home)
    assert set(page.buttons) == set(games.GAME_WIDGETS) and len(page.buttons) == 6
    page.back_button.click()
    assert at(home, "home")


def test_a_wrong_key_gets_you_nothing(qtbot, home):
    d = open_box(qtbot, home)
    d.key.setText("wrong")
    d.play.click()
    qtbot.waitUntil(lambda: d.message.text() == "Wrong master key.", timeout=5000)
    assert at(home, "home") and d.play.isEnabled() and d.unlock.isEnabled()


def test_enter_with_no_file_means_play(qtbot, home):
    d = open_box(qtbot, home)
    d.key.setText(KEY)
    qtbot.keyClick(d.key, Qt.Key_Return)
    qtbot.waitUntil(lambda: at(home, "arcade"), timeout=5000)


def test_closing_the_box_mid_check_goes_nowhere(qtbot, home):
    d = open_box(qtbot, home)
    d.key.setText(KEY)
    d.play.click()
    d.reject()
    qtbot.wait(400)
    assert at(home, "home")


@pytest.mark.parametrize("won", [True, False])
def test_a_game_ends_back_at_the_picker(qtbot, home, monkeypatch, won):
    heard = []
    page = get_to_picker(qtbot, home)
    page.buttons["minesweeper"].click()
    game = page.current_game
    assert game is not None and page.inner.currentWidget() is game and page.leave_button.isVisible()
    monkeypatch.setattr(audio, "play_sound", heard.append)
    game.win() if won else game.lose()
    assert page.current_game is None and page.inner.currentWidget() is page.picker
    assert not page.leave_button.isVisible()
    assert "Minesweeper" in page.message.text()
    assert ("win" if won else "lose") in heard
    page.buttons["piano"].click()               # and you can go again
    assert page.current_game is not None


def test_leaving_a_game_halfway(qtbot, home):
    page = get_to_picker(qtbot, home)
    page.buttons["safecracker"].click()
    page.leave_button.click()
    assert page.current_game is None and page.inner.currentWidget() is page.picker


def test_the_key_box_pauses_the_game(qtbot, home):
    page = get_to_picker(qtbot, home)
    page.buttons["safecracker"].click()
    game = page.current_game
    d = open_box(qtbot, home)
    assert game.paused and not d.can_skip
    d.reject()
    assert not game.paused and page.current_game is game


def test_opening_a_locked_file_ends_the_game(qtbot, home, tmp_path, monkeypatch):
    f = tmp_path / "a.txt"
    f.write_text("hi")
    locked = lock_in_place(f)
    page = get_to_picker(qtbot, home)
    page.buttons["safecracker"].click()
    game = page.current_game
    seen = []
    from notcrypto.ui import window
    monkeypatch.setattr(window, "ask_decrypt", lambda *_: seen.append(game.paused))
    home.open_locked_file(locked, ask=True)             # "Not now"
    assert seen == [True] and not game.paused and page.current_game is game
    home.open_locked_file(locked, ask=False)
    assert page.current_game is None
    g = home.page("gauntlet")
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=5000)
    # There's a file on the line now, so no wandering off to play something else.
    assert open_box(qtbot, home).play is None


def test_not_offered_before_you_are_in(qtbot):
    set_master_key(KEY)
    w = make_window(qtbot)
    assert open_box(qtbot, w).play is None
    w.master_dialog.reject()
    w.page("download").done.disconnect()
    agree(qtbot, w)
    assert open_box(qtbot, w).play is None


def test_not_offered_without_a_key(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    assert load_fingerprint() is None
    assert open_box(qtbot, w).play is None


@pytest.mark.parametrize("size", [(1100, 800), (900, 680), (1500, 950)])
def test_it_all_fits(qtbot, home, size):
    home.resize(*size)
    page = get_to_picker(qtbot, home)
    for name in page.buttons:
        page.buttons[name].click()
        assert page.leave_button.geometry().right() < home.mute_button.x()
        page.current_game.lose()
        qtbot.wait(2)
        check_text_fits(home, f"{name} {size}")
    d = open_box(qtbot, home)
    qtbot.wait(5)
    check_text_fits(d, "key box")


def test_leave_does_not_cover_the_color_swatches(qtbot):
    from notcrypto.ui.games.colorbynumber import ColorByNumberWidget
    w = make_window(qtbot)
    w.resize(900, 680)
    w.show_page("arcade")
    page = w.page("arcade")
    page.play("colorbynumber")
    qtbot.wait(5)
    assert isinstance(page.current_game, ColorByNumberWidget)
    from PySide6.QtWidgets import QAbstractButton, QLabel
    spot = page.leave_button.geometry()
    for x in page.current_game.findChildren(QAbstractButton) + page.current_game.findChildren(QLabel):
        if x.isVisible() and (not isinstance(x, QLabel) or x.text()):
            r = x.rect().translated(x.mapTo(page, x.rect().topLeft()))
            assert not r.intersects(spot), x.objectName()
