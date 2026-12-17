"""Please Wait: an hour-long progress bar, or drag the heavy needle to FINISH. Slowly."""

from __future__ import annotations

from time import monotonic

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from notcrypto.games.pleasewait import NeedleModel
from notcrypto.ui.games.base import GameWidget, format_seconds
from notcrypto.ui.theme import COLORS

SLIP_MESSAGE = "The needle slipped. Too fast. Patience is a virtue (allegedly)."
MARGIN = 40
KNOB = 34
BAR_H = 26


class NeedleTrack(QWidget):
    def __init__(self, game: "PleaseWaitWidget") -> None:
        super().__init__()
        self.game = game
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._last_move = monotonic()

    def span(self) -> float:
        return max(1, self.width() - 2 * MARGIN)

    def x_for(self, frac: float) -> float:
        return MARGIN + frac * self.span()

    def frac_at(self, x: float) -> float:
        return min(1.0, max(0.0, (x - MARGIN) / self.span()))

    def _mid_y(self) -> int:
        return self.height() // 2

    def needle_rect(self) -> QRect:
        x = int(self.x_for(self.game.model.pos))
        return QRect(x - KNOB // 2, self._mid_y() - KNOB // 2, KNOB, KNOB)

    def paintEvent(self, event: QPaintEvent) -> None:
        m = self.game.model
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = self._mid_y()
        bar = QRectF(MARGIN, y - BAR_H / 2, self.span(), BAR_H)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["panel"]))
        p.drawRoundedRect(bar, BAR_H / 2, BAR_H / 2)
        if m.pos > 0:
            p.setBrush(QColor(COLORS["pink"]))
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(BAR_H, bar.width() * m.pos),
                                     BAR_H), BAR_H / 2, BAR_H / 2)
        knob = QRectF(self.needle_rect())
        p.setBrush(QColor(COLORS["butter"] if m.held else COLORS["mint"]))
        p.setPen(QColor(COLORS["ink"]))
        p.drawEllipse(knob)
        font = QFont(self.font())
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(COLORS["lavender"]))
        label_y = int(y + BAR_H / 2 + 12)
        p.drawText(QRect(MARGIN - 20, label_y, 100, 24), Qt.AlignLeft, "START")
        p.drawText(QRect(int(MARGIN + self.span() - 80), label_y, 100, 24), Qt.AlignRight, "FINISH")
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.game.is_finished:
            return
        if self.needle_rect().adjusted(-6, -6, 6, 6).contains(event.position().toPoint()):
            self.game.model.grab()
            self._last_move = monotonic()
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        m = self.game.model
        if not m.held or self.game.is_finished:
            return
        now = monotonic()
        m.drag_to(self.frac_at(event.position().x()), now - self._last_move)
        self._last_move = now
        if m.finished:
            self.game.win()
        elif not m.held:
            self.game.flash(SLIP_MESSAGE)
        self.game.refresh()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.game.model.held:
            self.game.model.release()
            self.update()


class PleaseWaitWidget(GameWidget):
    TITLE = "Please Wait"
    MUSIC = "lobby"  # a hold queue gets hold music
    INSTRUCTIONS = ("Please wait while we decrypt. Or grab the needle and drag it to FINISH. "
                    "Slowly. It's heavy, and it slips if you rush or let go.")
    TIME_LIMIT = None

    def __init__(self, progress_label: str = "", parent: QWidget | None = None) -> None:
        self.model = NeedleModel()
        super().__init__(progress_label, parent)
        self.refresh()

    def build(self, body: QVBoxLayout) -> None:
        body.addStretch(1)
        wait = QLabel("⏳ Please wait while we decrypt ⏳", alignment=Qt.AlignCenter)
        wait.setStyleSheet(f"color: {COLORS['pink']}; font-size: 26px; font-weight: 800;")
        body.addWidget(wait)
        self.time_label = QLabel(objectName="time-left", alignment=Qt.AlignCenter)
        self.time_label.setStyleSheet(f"color: {COLORS['butter']}; font-size: 20px; font-weight: 700;")
        body.addWidget(self.time_label)
        self.track = NeedleTrack(self)
        body.addWidget(self.track)
        self.flash_label = QLabel(objectName="flash", alignment=Qt.AlignCenter, wordWrap=True)
        self.flash_label.setStyleSheet("color: #ff8fb1; font-size: 16px;")
        body.addWidget(self.flash_label)
        body.addStretch(2)

    def flash(self, message: str) -> None:
        self.flash_label.setText(message)
        QTimer.singleShot(3000, self, lambda: self.flash_label.setText(""))

    def refresh(self) -> None:
        m = self.model
        self.time_label.setText(
            f"Time remaining: {format_seconds(m.total * (1 - m.pos))}   ({m.pos * 100:.1f}%)")
        self.track.update()

    def advance(self, dt: float) -> None:
        super().advance(dt)
        if not self.paused:
            self.step(dt)

    def step(self, dt: float) -> None:
        if self.is_finished:
            return
        if self.model.finished:
            self.win()
            return
        self.model.tick(dt)
        self.refresh()
        if self.model.finished:
            self.win()
