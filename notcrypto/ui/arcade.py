"""One game, just for fun: behind the master key, with no file at stake."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.ui import games
from notcrypto.ui.art import GAME_NAMES
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import display_font
from notcrypto.ui.vault import Button, FadeStack, VaultScreen

PICK_ONE = "No file, no stakes. You're choosing to do this."


class Picker(VaultScreen):
    def __init__(self) -> None:
        super().__init__()
        self.panel.addWidget(self.heading("Pick a game", "arcade-title", px=50))
        self.panel.addSpacing(16)
        self.message = self.label(PICK_ONE, "arcade-message")
        self.panel.addWidget(self.message)
        self.panel.addStretch(1)
        self.buttons: dict[str, Button] = {}
        for game_id, name in GAME_NAMES.items():
            b = self.buttons[game_id] = Button(name, f"play-{game_id}", "outline",
                                               align=Qt.AlignLeft, height=46)
            self.panel.addWidget(b)
            self.panel.addSpacing(8)
        self.panel.addSpacing(8)
        self.back_button = Button("Back to home", "arcade-back", "text", align=Qt.AlignLeft,
                                  height=46)
        self.panel.addWidget(self.back_button)
        self.stage.addStretch(1)
        self.stage.addWidget(big := self.label("Play", px=64, maker=display_font, wrap=False))
        big.setAlignment(Qt.AlignCenter)
        self.stage.addStretch(1)


class ArcadePage(QWidget):
    home = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.current_game: GameWidget | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.inner = FadeStack()
        outer.addWidget(self.inner)
        self.picker = Picker()
        self.inner.addWidget(self.picker)
        self.message, self.buttons = self.picker.message, self.picker.buttons
        self.back_button = self.picker.back_button
        self.back_button.clicked.connect(self.home.emit)
        for game_id, b in self.buttons.items():
            b.clicked.connect(lambda _=False, g=game_id: self.play(g))

        # Where Save sits during the real run, except that this one does something.
        self.leave_button = Button("Leave", "leave", "float", height=40)
        self.leave_button.setParent(self)
        self.leave_button.setFocusPolicy(Qt.NoFocus)
        self.leave_button.clicked.connect(self.stop)
        self.leave_button.hide()

    def play(self, game_id: str) -> None:
        if self.current_game is not None:
            return
        game = games.GAME_WIDGETS[game_id](progress_label="Just for fun")
        game.finished.connect(lambda won: self._on_result(game, game_id, won))
        self.current_game = game
        self.inner.addWidget(game)
        self.inner.change_to(game)
        self.leave_button.show()
        self.leave_button.raise_()
        self._place_leave()
        game.setFocus()

    def _on_result(self, game: GameWidget, game_id: str, won: bool) -> None:
        if game is not self.current_game:
            return
        self.stop()
        audio.play_sound("win" if won else "lose")
        name = GAME_NAMES[game_id]
        self.message.setText(f"You beat {name}. It unlocked nothing." if won else
                             f"You lost {name}. On purpose, we assume.")

    def stop(self) -> None:
        """Back to the picker, dropping any game that's on."""
        self.message.setText(PICK_ONE)
        self.leave_button.hide()
        game, self.current_game = self.current_game, None
        if game is None:
            return
        game.paused = True
        self.inner.change_to(self.picker)
        self.inner.removeWidget(game)
        game.deleteLater()
        audio.play_music("lobby")
        audio.set_music_level(1.0)

    def _place_leave(self) -> None:
        self.leave_button.adjustSize()
        self.leave_button.move(self.width() - 16 - 40 - 8 - self.leave_button.width(), 16)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_leave()
