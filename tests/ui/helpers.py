"""Shared helpers for driving the whole NC101 window in tests."""

from __future__ import annotations

import random

from PySide6.QtCore import Qt, QTimer

from notcrypto.ui import games
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.window import MainWindow


def make_window(qtbot, **kw) -> MainWindow:
    kw.setdefault("rng", random.Random(7))
    kw.setdefault("fast", True)
    w = MainWindow(**kw)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    with qtbot.waitActive(w):
        w.activateWindow()
    return w


def pass_quiz(w: MainWindow) -> None:
    quiz = w.page("quiz")
    for _ in range(3):
        right = quiz.quiz.questions[quiz.quiz.number].answer
        next(b for b in quiz.buttons if b.text() == right).click()


def agree(qtbot, w: MainWindow) -> None:
    """Read the terms, agree, and pass the quiz."""
    terms = w.page("terms")
    bar = terms.text.verticalScrollBar()
    bar.setValue(bar.maximum())
    qtbot.mouseClick(terms.agree, Qt.LeftButton)
    pass_quiz(w)


def get_to_home(qtbot, w: MainWindow) -> None:
    agree(qtbot, w)
    qtbot.waitUntil(lambda: w.stack.currentWidget() is w.page("home"), timeout=5000)


def stub_games(monkeypatch, script: list, time_limit: float | None = None) -> None:
    """Every game finishes with the next scripted result (None: it never finishes)."""

    class Stub(GameWidget):
        TITLE = "Stub"
        TIME_LIMIT = time_limit

        def __init__(self, progress_label: str = "", parent=None) -> None:
            super().__init__(progress_label, parent)
            result = script.pop(0) if script else None
            if result is not None:
                QTimer.singleShot(10, self, lambda: self.win() if result else self.lose())

    for game_id in list(games.GAME_WIDGETS):
        monkeypatch.setitem(games.GAME_WIDGETS, game_id, Stub)
