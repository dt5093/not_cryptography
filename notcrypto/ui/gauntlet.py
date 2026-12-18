"""The gauntlet page: six games in a row, in its own stack, with a lobby between games."""

from __future__ import annotations

import random
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.fileformat import CorruptFileError, unlock_file
from notcrypto.gauntlet import Gauntlet, new_gauntlet
from notcrypto.ui import games
from notcrypto.ui.art import GAME_NAMES
from notcrypto.ui.dialogs import NoDialog
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, display_font, text_font
from notcrypto.ui.vault import Button, FadeStack, PathBox, Segments, VaultScreen, short_name
from notcrypto.ui.worker import run_in_thread


class Lobby(VaultScreen):
    """Between games: how far you've got on the glass, what's next in the middle of the dial."""

    def __init__(self) -> None:
        super().__init__()
        self.status = self.label("", "g-status", px=15, color="secondary")
        self.panel.addWidget(self.status)
        self.panel.addSpacing(10)
        self.panel.addWidget(self.heading("The gauntlet", px=50))
        self.panel.addSpacing(28)
        self.message = self.label("", "g-message", px=20, weight=500)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.panel.addWidget(self.message)
        self.panel.addSpacing(10)
        self.where = PathBox()
        self.panel.addWidget(self.where)
        self.panel.addStretch(1)
        self.failures = self.label("", "g-failures", px=15, color="secondary")
        self.panel.addWidget(self.failures)
        self.panel.addSpacing(16)
        self.segments = Segments(6, 0)
        self.panel.addWidget(self.segments)
        self.home_button = Button("Back to home", "g-home")
        self.panel.addSpacing(24)
        self.panel.addWidget(self.home_button, 0, Qt.AlignLeft)
        self.home_button.hide()

        self.stage.addStretch(1)
        self.above = self.label("", "g-above", px=16, color="secondary")
        self.name = self.label("", "g-next", px=34, maker=display_font)
        for lab in (self.above, self.name):
            lab.setAlignment(Qt.AlignCenter)
            self.stage.addWidget(lab)
        self.stage.addStretch(1)

    def show_next(self, above: str, name: str) -> None:
        self.above.setText(above)
        self.above.setVisible(bool(above))
        self.name.setText(name)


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
        self.inner = FadeStack()
        outer.addWidget(self.inner)

        # A note that floats over whatever is on screen, even a game.
        self.notice_label = QLabel(self, objectName="g-notice", alignment=Qt.AlignCenter,
                                   wordWrap=True)
        self.notice_label.setFont(text_font(16, 600))
        self.notice_label.setStyleSheet(f"background: {COLORS['butter']}; color: {COLORS['ink']};"
                                        " padding: 12px 20px; border-radius: 4px;")
        self.notice_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.notice_label.hide()
        self._notice_timer = QTimer(self, singleShot=True, interval=5000)
        self._notice_timer.timeout.connect(self.notice_label.hide)

        # Save, next to the sound button for the whole run. It doesn't.
        self.no_dialog: NoDialog | None = None
        self.save_button = Button("Save", "save", "float", height=40)
        self.save_button.setParent(self)
        self.save_button.setFocusPolicy(Qt.NoFocus)
        self.save_button.clicked.connect(self.save)
        self.save_button.hide()

        self.lobby = Lobby()
        self.status, self.message = self.lobby.status, self.lobby.message
        self.home_button = self.lobby.home_button
        self.home_button.clicked.connect(self.home.emit)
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
        self.save_button.show()
        self.save_button.raise_()
        self._place_save()
        self.lobby.where.show_path(None)
        self._announce("Get ready…")
        self._later(self._start_next)

    def _later(self, fn) -> None:
        run_id = self._run_id
        QTimer.singleShot(self.delay_ms, self, lambda: run_id == self._run_id and fn())

    def _announce(self, message: str) -> None:
        n, total = self.gauntlet.progress
        name = GAME_NAMES.get(self.gauntlet.current, "?") if not self.gauntlet.done else "-"
        self.status.setText(f"Game {n}/{total}")
        self.lobby.failures.setText(f"Failures so far: {self.failures}")
        self.lobby.segments.show_progress(n - 1, total)
        self.lobby.show_next("Next up", name)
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
        self.inner.change_to(game)
        game.setFocus()

    def _drop_game(self) -> None:
        game, self.current_game = self.current_game, None
        self.inner.change_to(self.lobby)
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
        audio.play_sound("win" if won else "lose")
        if won:
            self.gauntlet.win()
            message = "Nice. Don't get cocky."
        else:
            self.gauntlet.fail()
            self.failures += 1
            message = f"You lost {lost_name}. Back you go."
        if self.gauntlet.done:
            self.status.setText("All six games beaten")
            self.lobby.failures.setText(f"Failures along the way: {self.failures}")
            self.lobby.segments.show_progress(6, 6)
            self.lobby.show_next("", "Unlocking")
            self.message.setText("Running the Enigma backwards…")
            path = self.path
            run_in_thread(lambda: unlock_file(path, remove_locked=True),
                          lambda out: self._finished(f"Unlocked. {short_name(out.name)} is back.", out),
                          lambda e: self._finished(f"After all that, the file is broken: {e}"
                                                   if isinstance(e, (CorruptFileError, OSError))
                                                   else f"Something went wrong: {e}"))
            return
        self._announce(message)
        self._later(self._start_next)

    def _finished(self, message: str, out: Path | None = None) -> None:
        self.running = False
        audio.play_sound("unlocked" if out else "error")
        self.message.setText(message)
        self.lobby.where.show_path(out)
        self.lobby.show_next("", "Open" if out else "Stuck")
        self.home_button.show()
        self.save_button.hide()

    # Saving -----------------------------------------------------------------
    def save(self) -> None:
        game = self.current_game
        self.hold()
        if game is not None:
            game.paused = True
        self.no_dialog = NoDialog(self.window())
        self.no_dialog.finished.connect(lambda _r: self._told_no(game))
        self.no_dialog.open()

    def _told_no(self, game: GameWidget | None) -> None:
        if game is not None and game is self.current_game:
            game.paused = False
            game.setFocus()
        self.release()

    def _place_save(self) -> None:
        self.save_button.adjustSize()
        self.save_button.move(self.width() - 16 - 40 - 8 - self.save_button.width(), 16)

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
        self._finished(f"Force de-encrypted. {short_name(out.name)} is back.", out)

    def notice(self, text: str) -> None:
        """Show a message even while a game is on screen."""
        audio.play_sound("notice")
        self.message.setText(text)
        self.notice_label.setText(text)
        self._place_notice()
        self.notice_label.show()
        self.notice_label.raise_()
        self._notice_timer.start()

    def _place_notice(self) -> None:
        width = min(480, self.width() - 48)
        height = self.notice_label.heightForWidth(width)
        self.notice_label.setGeometry((self.width() - width) // 2, self.height() - height - 24,
                                      width, height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_notice()
        self._place_save()
