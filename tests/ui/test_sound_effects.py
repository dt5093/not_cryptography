"""Which sound plays when. The sounds themselves are checked in tests/test_sounds.py."""

import random

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from notcrypto import audio
from notcrypto.games.colorbynumber import UNPAINTED
from notcrypto.ui.vault import Button

from .helpers import get_to_home, make_window


@pytest.fixture
def heard(monkeypatch):
    played = []
    monkeypatch.setattr(audio, "play_sound", played.append)
    monkeypatch.setattr(audio, "call_card", lambda n: played.append(f"call {n}"))
    return played


# Menus and pop-ups ----------------------------------------------------------------

def test_every_button_clicks(qtbot, heard):
    b = Button("Hi")
    qtbot.addWidget(b)
    b.click()
    assert heard == ["press"]
    b.setEnabled(False)
    b.click()
    assert heard == ["press"]


def test_changing_screens_turns_the_dial(qtbot, heard):
    w = make_window(qtbot)
    assert heard == []                       # nothing as the app opens
    get_to_home(qtbot, w)
    heard.clear()
    w.show_page("lock")
    assert heard == ["turn"]
    w.show_page("lock")                      # already there
    assert heard == ["turn"]


def test_locking_a_file(qtbot, heard, tmp_path):
    w = make_window(qtbot)
    f = tmp_path / "a.txt"
    f.write_text("hi")
    w.page("lock").choose(f)
    qtbot.waitUntil(lambda: "locked" in heard, timeout=5000)
    heard.clear()
    w.page("lock").choose(tmp_path / "nope.txt")
    assert heard == ["error"]


def test_a_broken_file_buzzes(qtbot, heard, tmp_path):
    w = make_window(qtbot)
    f = tmp_path / "a.annoyed"
    f.write_text("junk")
    w.page("unlock").choose(f)
    qtbot.waitUntil(lambda: "error" in heard, timeout=5000)


def test_gauntlet_results(qtbot, heard, tmp_path):
    w = make_window(qtbot)
    g = w.page("gauntlet")
    for result, sound in ((True, "win"), (False, "lose")):
        g.start(tmp_path / "x.annoyed")
        g._start_next()
        heard.clear()
        g.current_game._finish(result)
        assert sound in heard
        g.running = False
    heard.clear()
    g._finished("done", tmp_path / "x")
    assert heard == ["unlocked"]
    heard.clear()
    g._finished("broken")
    assert heard == ["error"]
    g.notice("hey")
    assert heard == ["error", "notice"]


def test_popups(qtbot, heard):
    from notcrypto.ui.dialogs import DecryptDialog, MasterKeyDialog
    d = DecryptDialog(None, "a.annoyed")
    qtbot.addWidget(d)
    d.show()
    assert heard == ["notice"]
    m = MasterKeyDialog(None, None, False)
    qtbot.addWidget(m)
    m.show()
    heard.clear()
    m.new_key.setText("one")
    m.confirm_key.setText("two")
    m._save()
    assert heard == ["error"]
    m.new_key.setText("correct horse battery")
    m.confirm_key.setText("correct horse battery")
    m._save()
    assert heard == ["error", "locked"]


# Games ----------------------------------------------------------------------------

def click(w, pos, button=Qt.LeftButton):
    QTest.mouseClick(w, button, Qt.NoModifier, pos)


def shown(qtbot, w):
    qtbot.addWidget(w)
    w.resize(1100, 800)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_minesweeper(qtbot, heard):
    from notcrypto.ui.games.minesweeper import MinesweeperWidget
    g = shown(qtbot, MinesweeperWidget(rng=random.Random(1), boom_delay=0))
    board, m = g.board, g.model

    def at(x, y):
        return board.cell_rect(x, y).center()

    click(board, at(5, 5))
    assert heard == ["patch"]                # the first click opens a whole patch
    hidden = [(x, y) for y in range(m.h) for x in range(m.w) if not m.revealed[y][x]]
    mine = next(c for c in hidden if m.mines[c[1]][c[0]])
    safe = next(c for c in hidden if not m.mines[c[1]][c[0]] and m.count(*c))
    heard.clear()
    click(board, at(*mine), Qt.RightButton)
    click(board, at(*mine))                  # a flagged square is safe to click: nothing
    click(board, at(*mine), Qt.RightButton)
    click(board, at(5, 5), Qt.RightButton)   # can't flag an open square
    assert heard == ["flag", "unflag"]
    heard.clear()
    click(board, at(*safe))
    click(board, at(*safe))                  # already open, no flags
    assert heard == ["dig"]
    heard.clear()
    click(board, at(*mine))
    assert heard == ["boom"]


def test_color_by_number(qtbot, heard):
    from notcrypto.ui.games.colorbynumber import ColorByNumberWidget
    g = shown(qtbot, ColorByNumberWidget(rng=random.Random(1)))
    assert heard == []
    spot = g.grid.cell_rect(3, 3).center()
    g.swatches[2].click()
    click(g.grid, spot)
    click(g.grid, spot)                      # already that color
    assert heard == ["tick", "paint"]
    heard.clear()
    QTest.keyClick(g, Qt.Key_E)
    assert g.selected == UNPAINTED
    click(g.grid, spot)
    QTest.keyClick(g, Qt.Key_4)
    assert heard == ["tick", "erase", "tick"]


def test_please_wait(qtbot, heard):
    from notcrypto.ui.games.pleasewait import PleaseWaitWidget
    g = shown(qtbot, PleaseWaitWidget())
    g._timer.stop()
    track = g.track
    QTest.mousePress(track, Qt.LeftButton, Qt.NoModifier, track.needle_rect().center())
    assert heard == ["grab"]
    heard.clear()
    for frac in (0.005, 0.015, 0.018, 0.025):
        track.drag(frac, 1.0)
    assert heard == ["ratchet", "ratchet"]   # one per percent dragged
    heard.clear()
    track.drag(0.9, 0.01)
    assert heard == ["slip"]


def test_please_wait_is_quiet_when_you_just_wait(qtbot, heard):
    from notcrypto.ui.games.pleasewait import PleaseWaitWidget
    g = shown(qtbot, PleaseWaitWidget())
    g.step(600)
    assert heard == []


def test_loteria(qtbot, heard):
    from notcrypto.games.loteria import CARDS
    from notcrypto.ui.games.loteria import LoteriaWidget
    g = shown(qtbot, LoteriaWidget(rng=random.Random(1)))
    g._timer.stop()
    heard.clear()
    g._call()
    assert heard == ["flip", f"call {CARDS[g.game.current].number}"]
    you, called = g.game.you, set(g.game.called)
    cells = [(r, c) for r in range(5) for c in range(4)]
    wrong = next(x for x in cells if you.cards[x[0]][x[1]] not in called)
    heard.clear()
    g.mark(*wrong)
    assert heard == ["nope"]
    g.game.called.append(you.cards[wrong[0]][wrong[1]])
    g.mark(*wrong)
    g.mark(*wrong)                           # a second bean on the same card: nothing
    assert heard == ["nope", "bean"]
    heard.clear()
    g._neighbor_wins(g.game.opponents[0])
    assert heard == ["shuffle", f"call {audio.SHOUT}"]


def test_download_ticks_once_per_pack(qtbot, heard):
    from notcrypto.terms import PACK_NAMES
    from notcrypto.ui.pages import DownloadPage
    d = shown(qtbot, DownloadPage(fast=True))
    with qtbot.waitSignal(d.done, timeout=5000):
        d.start()
    assert 1 <= heard.count("tick") <= len(PACK_NAMES)
    assert heard[-1] == "ready"


def test_the_agree_button_waking_up(qtbot, heard):
    w = make_window(qtbot)
    t = w.page("terms")
    bar = t.text.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0)
    bar.setValue(bar.maximum())
    bar.setValue(0)
    bar.setValue(bar.maximum())
    assert heard.count("ready") == 1
