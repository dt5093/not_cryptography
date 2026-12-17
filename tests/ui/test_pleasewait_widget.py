from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QLabel

from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.pleasewait import PleaseWaitWidget


def make(qtbot):
    w = PleaseWaitWidget(progress_label="Game 1/6")
    qtbot.addWidget(w)
    w.resize(1100, 800)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_registered():
    assert GAME_WIDGETS["pleasewait"] is PleaseWaitWidget


def test_wins_when_needle_reaches_finish(qtbot):
    w = make(qtbot)
    w.model.pos = 1.0
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        w.step(0.1)
    assert sig.args == [True]


def test_yank_slips_and_flashes(qtbot):
    w = make(qtbot)
    t = w.track
    qtbot.mousePress(t, Qt.LeftButton, pos=t.needle_rect().center())
    qtbot.mouseMove(t, QPoint(t.width() - 5, t.needle_rect().center().y()))
    assert "slipped" in w.findChild(QLabel, "flash").text()
    assert w.model.pos < 0.5


def test_slow_drag_moves_needle(qtbot):
    w = make(qtbot)
    t = w.track
    start = t.needle_rect().center()
    qtbot.mousePress(t, Qt.LeftButton, pos=start)
    x0 = t.x_for(0.0)
    for i in range(1, 21):
        qtbot.wait(130)
        qtbot.mouseMove(t, QPoint(int(x0 + t.span() * 0.008 * i), start.y()))
    assert w.model.pos > 0.1


def test_time_label(qtbot):
    w = make(qtbot)
    assert "1:00:00" in w.findChild(QLabel, "time-left").text()
