"""What every game shares: the frosted panel with its title, instructions and countdown, and a
`finished` signal that fires exactly once."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.ui.theme import mono_font
from notcrypto.ui.vault import VaultScreen

TICK_MS = 100


def format_seconds(seconds: float) -> str:
    seconds = max(0, int(seconds + 0.999))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class GameWidget(VaultScreen):
    finished = Signal(bool)

    TITLE: str = ""
    INSTRUCTIONS: str = ""
    TIME_LIMIT: float | None = None
    MUSIC: str = "games"        # which track plays during this game (see notcrypto.audio)
    MUSIC_LEVEL: float = 1.0    # 0 pauses it, e.g. when you need to hear the game

    PANEL_WIDTH = 340
    PANEL_MARGINS = (36, 44, 36, 36)
    STAGE_MARGINS = (32, 32, 32, 32)
    DIAL = (1100, 800, 900, 0.09)    # out of the way, in the bottom corner

    def __init__(self, progress_label: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.progress_label = progress_label
        self.paused = False
        self.is_finished = False
        self._elapsed = 0.0

        # A wide game's panel has two columns: title and instructions, then its own controls.
        about, controls = self.panel, self.panel
        if self.SIDE == "top":
            row, about, controls = QHBoxLayout(), QVBoxLayout(), QVBoxLayout()
            row.setSpacing(56)
            about.setSpacing(0)      # or they'd inherit the row's 56
            controls.setSpacing(0)
            row.addLayout(about, 5)
            row.addLayout(controls, 6)
            controls.setContentsMargins(0, 0, 44, 0)      # clear of the sound button
            self.panel.addLayout(row)
        self.progress_text = self.label(self.progress_label, "game-progress", px=15,
                                        color="secondary")
        self.header = self.heading(self.TITLE, "game-header",
                                   px=40 if self.SIDE == "top" else 36)
        self.instructions = self.label(self.INSTRUCTIONS, "game-instructions", px=15)
        self.clock = self.label("", "game-clock", px=44, color="butter", maker=mono_font,
                                wrap=False)
        about.addWidget(self.progress_text)
        about.addSpacing(10)
        about.addWidget(self.header)
        about.addSpacing(18)
        about.addWidget(self.instructions)
        self.instructions.setVisible(bool(self.INSTRUCTIONS))
        self.progress_text.setVisible(bool(self.progress_label))

        self.build(controls, self.stage)
        if self.SIDE == "top":
            about.addStretch(1)
        self.panel.addWidget(self.clock)
        self.clock.setVisible(self.TIME_LIMIT is not None)
        self._update_header()

        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self, interval=TICK_MS)
        self._timer.timeout.connect(self._on_timer)
        self._timer.start()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_music(self.MUSIC)
        audio.set_music_level(self.MUSIC_LEVEL)

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        """Subclasses add their words and buttons to `panel`, and the game itself to `stage`."""

    def time_left(self) -> float | None:
        if self.TIME_LIMIT is None:
            return None
        return max(0.0, self.TIME_LIMIT - self._elapsed)

    def _update_header(self) -> None:
        left = self.time_left()
        if left is not None and self.clock.text() != format_seconds(left):
            self.clock.setText(format_seconds(left))

    def _on_timer(self) -> None:
        self.advance(self._clock.restart() / 1000)

    def advance(self, dt: float) -> None:
        """Move the game clock on by dt seconds (frozen while paused)."""
        if self.is_finished or self.paused:
            return
        self._elapsed += dt
        self._update_header()
        left = self.time_left()
        if left is not None and left <= 0:
            self.lose()

    def win(self) -> None:
        self._finish(True)

    def lose(self) -> None:
        self._finish(False)

    def _finish(self, result: bool) -> None:
        if self.is_finished:
            return
        self.is_finished = True
        self._timer.stop()
        self.finished.emit(result)
