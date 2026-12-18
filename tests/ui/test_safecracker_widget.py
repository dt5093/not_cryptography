import math
import random

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QLabel

from notcrypto.games.safecracker import SafeModel
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.safecracker import NOTCH_DEGREES, SafeCrackerWidget


def make(qtbot, combo=(5, 90, 10), size=(1100, 800)):
    w = SafeCrackerWidget(progress_label="Game 1/6", rng=random.Random(4))
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    if combo is not None:
        w.model = SafeModel(combo=combo)
        w.refresh()
    return w


def keys(qtbot, w, key, n):
    for _ in range(n):
        qtbot.keyClick(w, key)


def status(w):
    return w.findChild(QLabel, "safe-status").text()


def message(w):
    return w.findChild(QLabel, "safe-message").text()


def point(dial, degrees_clockwise_from_top):
    c = QPointF(dial.rect().center())
    r = min(dial.width(), dial.height()) * 0.35
    a = math.radians(degrees_clockwise_from_top)
    return QPointF(c.x() + r * math.sin(a), c.y() - r * math.cos(a))


def mouse(dial, kind, pos, held=True):
    buttons = Qt.LeftButton if held else Qt.NoButton
    ev = QMouseEvent(kind, pos, dial.mapToGlobal(pos.toPoint()), Qt.LeftButton, buttons,
                     Qt.NoModifier)
    QApplication.sendEvent(dial, ev)


def test_registered_with_a_90_second_clock():
    assert GAME_WIDGETS["safecracker"] is SafeCrackerWidget
    assert SafeCrackerWidget.TIME_LIMIT == 90


def test_starts_on_number_one_turning_right(qtbot):
    w = make(qtbot)
    assert "Number 1 of 3" in status(w) and "turn right" in status(w)
    assert w.model.position == 0


def test_landing_on_the_number_clicks_and_wobbles(qtbot):
    w = make(qtbot)
    keys(qtbot, w, Qt.Key_Right, 4)
    assert not w.dial.wobbling
    qtbot.keyClick(w, Qt.Key_Right)
    assert w.last_result == "click"
    assert w.dial.wobbling


def test_one_past_slips_back_with_the_same_combo(qtbot):
    w = make(qtbot)
    keys(qtbot, w, Qt.Key_Right, 6)
    assert w.last_result == "slip"
    assert "same combination" in message(w)
    assert (w.model.step, w.model.position, w.model.combo) == (0, 0, (5, 90, 10))
    assert "Number 1 of 3" in status(w)


def test_locking_in_moves_to_number_two_turning_left(qtbot):
    w = make(qtbot)
    keys(qtbot, w, Qt.Key_Right, 5)
    qtbot.keyClick(w, Qt.Key_Left)
    assert w.model.step == 1
    assert "Number 2 of 3" in status(w) and "turn left" in status(w)
    assert w.segments.filled == 1 and w.segments.count == 3


def test_solving_by_keys_wins(qtbot):
    w = make(qtbot)
    keys(qtbot, w, Qt.Key_Right, 5)
    keys(qtbot, w, Qt.Key_Left, 15)    # lock 5, then 4 -> 90
    qtbot.keyClick(w, Qt.Key_Right)    # lock 90 -> 91
    keys(qtbot, w, Qt.Key_Right, 19)   # 91 -> 10
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.keyClick(w, Qt.Key_Left)
    assert sig.args == [True]


def test_drag_turns_the_dial_clockwise_to_the_right(qtbot):
    w = make(qtbot)
    d = w.dial
    mouse(d, QEvent.MouseButtonPress, point(d, 0))
    mouse(d, QEvent.MouseMove, point(d, 3 * NOTCH_DEGREES + 1))
    mouse(d, QEvent.MouseButtonRelease, point(d, 3 * NOTCH_DEGREES + 1), held=False)
    assert w.model.position == 3


def test_a_fast_drag_that_jumps_past_the_number_still_slips(qtbot):
    w = make(qtbot)
    d = w.dial
    mouse(d, QEvent.MouseButtonPress, point(d, 0))
    mouse(d, QEvent.MouseMove, point(d, 8 * NOTCH_DEGREES + 1))   # one big jump: 0 -> 8
    assert w.last_result == "slip"
    assert w.model.position == 0
    mouse(d, QEvent.MouseButtonRelease, point(d, 8 * NOTCH_DEGREES + 1), held=False)


def test_drag_counter_clockwise_turns_left(qtbot):
    w = make(qtbot, combo=(5, 90, 10))
    keys(qtbot, w, Qt.Key_Right, 5)
    d = w.dial
    mouse(d, QEvent.MouseButtonPress, point(d, 0))
    mouse(d, QEvent.MouseMove, point(d, -(2 * NOTCH_DEGREES + 1)))
    assert w.model.step == 1 and w.model.position == 3


def test_time_out_loses(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        w.advance(91)
    assert sig.args == [False]


def test_clock_stops_while_paused(qtbot):
    w = make(qtbot)
    w.paused = True
    w.advance(200)
    assert not w.is_finished


def test_new_widget_new_combination():
    combos = {SafeModel(rng=random.Random(s)).combo for s in range(5)}
    assert len(combos) == 5


def test_fits_the_smallest_window(qtbot):
    w = make(qtbot, size=(900, 600))
    assert w.dial.width() >= 260 and w.dial.height() >= 260
    for name in ("safe-status", "safe-message"):
        lab = w.findChild(QLabel, name)
        assert lab.isVisible() or name == "safe-message"
        assert w.rect().contains(lab.geometry().translated(lab.parentWidget().pos()))


def record_sounds(monkeypatch):
    from notcrypto import audio
    played = []
    monkeypatch.setattr(audio, "play_tone",
                        lambda hz, dur=0.3, volume=1.0: played.append((hz, volume)))
    return played


def test_a_quiet_beep_gets_louder_as_you_approach(qtbot, monkeypatch):
    from notcrypto.ui.games.safecracker import APPROACH_HZ, APPROACH_NOTCHES, CLICK_HZ
    played = record_sounds(monkeypatch)
    w = make(qtbot, combo=(20, 90, 10))
    for _ in range(20 - APPROACH_NOTCHES - 1):
        w.turn(+1)
    assert played == []                                  # far away: silence
    for _ in range(APPROACH_NOTCHES):
        w.turn(+1)
    beeps = [v for hz, v in played if hz == APPROACH_HZ]
    assert len(beeps) == APPROACH_NOTCHES
    assert beeps == sorted(beeps) and beeps[0] < beeps[-1]   # louder as it gets closer
    w.turn(+1)                                           # on the number
    assert played[-1] == (CLICK_HZ, 1.0)
    assert max(beeps) < 0.5                              # the beep stays quieter than the click
