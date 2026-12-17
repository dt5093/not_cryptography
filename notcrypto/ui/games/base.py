"""What every game shares: the pink header with its countdown, the instructions, and a
`finished` signal that fires exactly once."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from notcrypto import audio

TICK_MS = 100


def format_seconds(seconds: float) -> str:
    seconds = max(0, int(seconds + 0.999))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class GameWidget(QWidget):
    finished = Signal(bool)

    TITLE: str = ""
    INSTRUCTIONS: str = ""
    TIME_LIMIT: float | None = None
    MUSIC: str = "games"        # which track plays during this game (see notcrypto.audio)
    MUSIC_LEVEL: float = 1.0    # 0 pauses it, e.g. when you need to hear the game

    def __init__(self, progress_label: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.progress_label = progress_label
        self.paused = False
        self.is_finished = False
        self._elapsed = 0.0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = QLabel(objectName="game-header", alignment=Qt.AlignCenter)
        outer.addWidget(self.header)
        self.instructions = QLabel(self.INSTRUCTIONS, objectName="game-instructions",
                                   alignment=Qt.AlignCenter, wordWrap=True)
        outer.addWidget(self.instructions)
        self.instructions.setVisible(bool(self.INSTRUCTIONS))
        for label in (self.header, self.instructions):  # room for the 🔊 button, both sides
            label.setContentsMargins(56, 0, 56, 0)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(24, 8, 24, 24)
        outer.addLayout(self.body, 1)

        self.build(self.body)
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

    def build(self, body: QVBoxLayout) -> None:
        """Subclasses add their widgets to `body`."""

    def time_left(self) -> float | None:
        if self.TIME_LIMIT is None:
            return None
        return max(0.0, self.TIME_LIMIT - self._elapsed)

    def _header_text(self) -> str:
        parts = [p for p in (self.progress_label, self.TITLE) if p]
        left = self.time_left()
        if left is not None:
            parts.append(f"⏱ {format_seconds(left)}")
        return "  ·  ".join(parts)

    def _update_header(self) -> None:
        self.header.setText(self._header_text())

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
