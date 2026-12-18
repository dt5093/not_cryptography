from PySide6.QtWidgets import QLabel

from notcrypto.ui.games.base import GameWidget


class Timed(GameWidget):
    TITLE = "Timed"
    TIME_LIMIT = 30


class Untimed(GameWidget):
    TITLE = "Untimed"
    TIME_LIMIT = None


def make(qtbot, cls=Timed):
    w = cls(progress_label="Game 1/6")
    qtbot.addWidget(w)
    return w


def text(w, name):
    return w.findChild(QLabel, name).text()


def test_panel_shows_progress_title_and_clock(qtbot):
    w = make(qtbot)
    assert text(w, "game-progress") == "Game 1/6"
    assert text(w, "game-header") == "Timed"
    assert text(w, "game-clock") == "00:30"
    w.advance(5)
    assert text(w, "game-clock") == "00:25"


def test_a_game_without_a_limit_has_no_clock(qtbot):
    assert make(qtbot, Untimed).findChild(QLabel, "game-clock").isHidden()


def test_running_out_of_time_loses(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        w.advance(31)
    assert sig.args == [False]


def test_paused_clock_does_not_move(qtbot):
    w = make(qtbot)
    w.paused = True
    w.advance(100)
    assert w.time_left() == 30
    assert not w.is_finished


def test_finished_fires_once(qtbot):
    w = make(qtbot)
    results = []
    w.finished.connect(results.append)
    w.win()
    w.lose()
    assert results == [True]


def test_no_time_limit_never_loses(qtbot):
    w = make(qtbot, Untimed)
    results = []
    w.finished.connect(results.append)
    w.advance(10_000)
    assert results == [] and w.time_left() is None


def test_only_safecracker_has_a_clock():
    from notcrypto.ui.games import GAME_WIDGETS
    assert "runaway" not in GAME_WIDGETS
    limits = {game_id: cls.TIME_LIMIT for game_id, cls in GAME_WIDGETS.items()}
    assert limits.pop("safecracker") == 90
    assert limits and all(limit is None for limit in limits.values()), limits
