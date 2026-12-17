import random

from PySide6.QtCore import Qt

from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.runaway import RunawayWidget


def make(qtbot):
    w = RunawayWidget(progress_label="Game 1/5", rng=random.Random(3))
    qtbot.addWidget(w)
    w.resize(1100, 800)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_registered():
    assert GAME_WIDGETS["runaway"] is RunawayWidget


def test_click_button_wins(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.arena, Qt.LeftButton, pos=w.arena.button_rect().center())
    assert sig.args == [True]


def test_hover_makes_it_flee(qtbot):
    w = make(qtbot)
    before = w.arena.button_rect()
    qtbot.mouseMove(w.arena, before.center())
    assert w.arena.button_rect() != before
    qtbot.waitUntil(lambda: w.arena.shown_rect() == w.arena.button_rect(), timeout=1000)


def test_timeout_loses(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        w.advance(31)
    assert sig.args == [False]


def test_keyboard_cannot_press_it(qtbot):
    w = make(qtbot)
    results = []
    w.finished.connect(results.append)
    for key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
        qtbot.keyClick(w, key)
        qtbot.keyClick(w.arena, key)
    assert results == []


def hover(arena, pos):
    """Deliver a real mouse-move event (qtbot.mouseMove can drop repeats offscreen)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    p = QPointF(pos)
    ev = QMouseEvent(QMouseEvent.MouseMove, p, arena.mapToGlobal(p), Qt.NoButton, Qt.NoButton,
                     Qt.NoModifier)
    QApplication.sendEvent(arena, ev)


def test_catch_it_while_dizzy(qtbot):
    w = make(qtbot)
    t = [50.0]
    w.arena.clock = lambda: t[0]
    hover(w.arena, w.arena.button_rect().center())  # it teleports
    t[0] += 0.6
    landed = w.arena.button_rect()
    hover(w.arena, landed.center())  # still dizzy: it stays put
    assert w.arena.button_rect() == landed
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.arena, Qt.LeftButton, pos=landed.center())
    assert sig.args == [True]


def test_runs_again_once_the_dizziness_wears_off(qtbot):
    w = make(qtbot)
    t = [50.0]
    w.arena.clock = lambda: t[0]
    hover(w.arena, w.arena.button_rect().center())
    t[0] += 0.85
    landed = w.arena.button_rect()
    hover(w.arena, landed.center())
    assert w.arena.button_rect() != landed


def test_glide_is_slow_enough_to_follow():
    from notcrypto.ui.games.runaway import HOP_MS
    assert HOP_MS == 250
