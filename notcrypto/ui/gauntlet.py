"""The gauntlet page: six games in a row, in its own stack, with a lobby between games."""

from __future__ import annotations

import random
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.fileformat import CorruptFileError, unlock_file
from notcrypto.gauntlet import Gauntlet, new_gauntlet
from notcrypto.ui import games
from notcrypto.ui.art import GAME_NAMES
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS
from notcrypto.ui.worker import run_in_thread


class GauntletPage(QWidget):
    home = Signal()

    def __init__(self, rng: random.Random, fast: bool = False) -> None:
        super().__init__()
        self.rng = rng
        self.delay_ms = 50 if fast else 2000
        self.path: Path | None = None
        self.gauntlet: Gauntlet = new_gauntlet(rng)
        self.failures = 0
        self.running = False
        self.forced = False
        self.current_game: GameWidget | None = None
        self._run_id = 0
        self._held = False
        self._start_waiting = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.message = QLabel(objectName="g-message", alignment=Qt.AlignCenter, wordWrap=True)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.message.setStyleSheet(f"color: {COLORS['butter']}; font-size: 18px; font-weight: 700;"
                                   " padding: 6px;")
        self.notice_label = QLabel(objectName="g-notice", alignment=Qt.AlignCenter, wordWrap=True)
        self.notice_label.setStyleSheet(f"background: {COLORS['butter']}; color: {COLORS['ink']};"
                                        " font-weight: 800; padding: 8px;")
        self.notice_label.hide()
        outer.addWidget(self.notice_label)
        self.inner = QStackedWidget()
        outer.addWidget(self.inner, 1)
        self._notice_timer = QTimer(self, singleShot=True, interval=5000)
        self._notice_timer.timeout.connect(self.notice_label.hide)

        self.lobby = QWidget()
        lay = QVBoxLayout(self.lobby)
        lay.addStretch(1)
        head = QLabel("⚔  THE GAUNTLET  ⚔", alignment=Qt.AlignCenter)
        head.setStyleSheet(f"color: {COLORS['pink']}; font-size: 34px; font-weight: 900;")
        lay.addWidget(head)
        self.status = QLabel(objectName="g-status", alignment=Qt.AlignCenter)
        self.status.setStyleSheet(f"color: {COLORS['lavender']}; font-size: 18px;")
        lay.addWidget(self.status)
        lay.addWidget(self.message)
        self.home_button = QPushButton("Back to home", objectName="g-home")
        self.home_button.clicked.connect(self.home.emit)
        lay.addWidget(self.home_button, 0, Qt.AlignHCenter)
        lay.addStretch(2)
        self.inner.addWidget(self.lobby)

    # Starting ---------------------------------------------------------------
    def start(self, path: Path) -> None:
        self._run_id += 1
        self.path = path
        self.gauntlet = new_gauntlet(self.rng)
        self.failures = 0
        self.running, self.forced = True, False
        self._start_waiting = False
        self._drop_game()
        self.home_button.hide()
        self._announce("Get ready…")
        self._later(self._start_next)

    def _later(self, fn) -> None:
        run_id = self._run_id
        QTimer.singleShot(self.delay_ms, self, lambda: run_id == self._run_id and fn())

    def _announce(self, message: str) -> None:
        n, total = self.gauntlet.progress
        name = GAME_NAMES.get(self.gauntlet.current, "?") if not self.gauntlet.done else "-"
        self.status.setText(f"Game {n}/{total}: {name}\nFailures so far: {self.failures}")
        self.message.setText(message)

    def _start_next(self) -> None:
        if not self.running or self.forced:
            return
        if self._held:
            self._start_waiting = True
            return
        n, total = self.gauntlet.progress
        game = games.GAME_WIDGETS[self.gauntlet.current](progress_label=f"Game {n}/{total}")
        game.finished.connect(lambda won, g=game: self._on_result(g, won))
        self.current_game = game
        self.inner.addWidget(game)
        self.inner.setCurrentWidget(game)
        game.setFocus()

    def _drop_game(self) -> None:
        game, self.current_game = self.current_game, None
        self.inner.setCurrentWidget(self.lobby)
        audio.play_music("lobby")
        audio.set_music_level(1.0)
        if game is not None:
            game.paused = True
            self.inner.removeWidget(game)
            game.deleteLater()

    # Results ----------------------------------------------------------------
    def _on_result(self, game: GameWidget, won: bool) -> None:
        if game is not self.current_game or self.forced:
            return
        lost_name = GAME_NAMES.get(self.gauntlet.current, "that")
        self._drop_game()
        if won:
            self.gauntlet.win()
            message = "Nice. Don't get cocky."
        else:
            self.gauntlet.fail()
            self.failures += 1
            message = f"You lost {lost_name}. Back you go."
        if self.gauntlet.done:
            self.status.setText(f"All six games beaten!\nFailures along the way: {self.failures}")
            self.message.setText("Running the Enigma backwards…")
            path = self.path
            run_in_thread(lambda: unlock_file(path, remove_locked=True),
                          lambda out: self._finished(f"🎉 UNLOCKED 🎉\n\nYour file is at:\n{out}"),
                          lambda e: self._finished(f"After all that, the file is broken: {e}"
                                                   if isinstance(e, (CorruptFileError, OSError))
                                                   else f"Something went wrong: {e}"))
            return
        self._announce(message)
        self._later(self._start_next)

    def _finished(self, message: str) -> None:
        self.running = False
        self.message.setText(message)
        self.home_button.show()

    # Master key -------------------------------------------------------------
    def hold(self) -> None:
        """Don't start the next game until release() (the master key box is open)."""
        self._held = True

    def release(self) -> None:
        self._held = False
        if self._start_waiting:
            self._start_waiting = False
            self._start_next()

    def skip_level(self) -> None:
        if self.current_game is not None and not self.forced:
            self.current_game.paused = False
            self.current_game.win()

    def force_finish(self, out: Path) -> None:
        self.forced = True
        self._run_id += 1
        self._drop_game()
        self.status.setText("Master key used. The games have been skipped.")
        self._finished(f"🔓 FORCE DE-ENCRYPTED 🔓\n\nYour file is at:\n{out}")

    def notice(self, text: str) -> None:
        """Show a message even while a game is on screen."""
        self.message.setText(text)
        self.notice_label.setText(text)
        self.notice_label.show()
        self._notice_timer.start()
