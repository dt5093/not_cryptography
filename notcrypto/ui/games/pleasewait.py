"""Please Wait: an hour-long progress bar, or drag the heavy needle to FINISH. Slowly."""

from __future__ import annotations

from time import monotonic

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.pleasewait import NeedleModel
from notcrypto.ui.games.base import GameWidget, format_seconds
from notcrypto.ui.theme import COLORS, mono_font, text_font

SLIP_MESSAGE = "The needle slipped. Too fast. Patience is a virtue (allegedly)."
MARGIN = 40
KNOB = 34
BAR_H = 8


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
        p.setBrush(QColor(237, 241, 236, 46))
        p.drawRoundedRect(bar, 2, 2)
        if m.pos > 0:
            p.setBrush(QColor(COLORS["butter"]))
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * m.pos, BAR_H), 2, 2)
        # The needle: a heavy block with a grip.
        knob = QRectF(self.needle_rect()).adjusted(4, -6, -4, 6)
        front = QColor(COLORS["pink_hover"] if m.held else COLORS["pink"])
        p.setBrush(front)
        p.drawRoundedRect(knob, 4, 4)
        p.setPen(QPen(QColor(COLORS["ink"]), 1.75, Qt.SolidLine, Qt.RoundCap))
        for dx in (-4, 0, 4):
            x = knob.center().x() + dx
            p.drawLine(QPointF(x, knob.center().y() - 7), QPointF(x, knob.center().y() + 7))
        p.setFont(text_font(15))
        p.setPen(QColor(COLORS["secondary"]))
        label_y = int(y + 36)
        p.drawText(QRect(MARGIN, label_y, 100, 24), Qt.AlignLeft, "Start")
        p.drawText(QRect(int(MARGIN + self.span() - 100), label_y, 100, 24), Qt.AlignRight,
                   "Finish")
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.game.is_finished:
            return
        if self.needle_rect().adjusted(-6, -6, 6, 6).contains(event.position().toPoint()):
            self.game.model.grab()
            audio.play_sound("grab")
            self._last_move = monotonic()
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        m = self.game.model
        if not m.held or self.game.is_finished:
            return
        now = monotonic()
        self.drag(self.frac_at(event.position().x()), now - self._last_move)
        self._last_move = now

    def drag(self, frac: float, dt: float) -> None:
        m = self.game.model
        before = int(m.pos * 100)
        m.drag_to(frac, dt)
        if not m.held:
            audio.play_sound("slip")
        elif int(m.pos * 100) > before:
            audio.play_sound("ratchet")      # one click for every percent you gain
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
    SIDE = "top"                     # so the track gets the window's full width
    PANEL_MARGINS = (40, 44, 40, 34)
    STAGE_MARGINS = (0, 0, 0, 0)
    DIAL = (860, 160, 900, 0.36)
    TITLE = "Please Wait"
    MUSIC = "lobby"  # a hold queue gets hold music
    INSTRUCTIONS = ("Please wait while we decrypt. Or grab the needle and drag it to the finish. "
                    "Slowly. It's heavy, and it slips if you rush or let go.")
    TIME_LIMIT = None

    def __init__(self, progress_label: str = "", parent: QWidget | None = None) -> None:
        self.model = NeedleModel()
        super().__init__(progress_label, parent)
        self.refresh()

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        stage.addStretch(2)
        wait = self.heading("Please wait while we decrypt", px=26)
        wait.setContentsMargins(MARGIN, 0, MARGIN, 0)
        stage.addWidget(wait)
        stage.addSpacing(4)
        self.time_label = self.label("", "time-left", px=84, color="butter", maker=mono_font,
                                     wrap=False)
        self.time_label.setContentsMargins(MARGIN, 0, MARGIN, 0)
        stage.addWidget(self.time_label)
        self.percent = self.label("", "percent", px=17, color="secondary")
        self.percent.setContentsMargins(MARGIN, 0, MARGIN, 0)
        stage.addWidget(self.percent)
        stage.addSpacing(16)
        self.track = NeedleTrack(self)
        stage.addWidget(self.track)
        self.flash_label = self.label(" ", "flash", color="red", weight=600)
        self.flash_label.setContentsMargins(MARGIN, 0, MARGIN, 0)
        stage.addWidget(self.flash_label)
        stage.addStretch(3)

    def flash(self, message: str) -> None:
        self.flash_label.setText(message)
        QTimer.singleShot(3000, self, lambda: self.flash_label.setText(" "))

    def refresh(self) -> None:
        m = self.model
        self.time_label.setText(format_seconds(m.total * (1 - m.pos)))
        self.percent.setText(f"remaining ({m.pos * 100:.1f}% done)")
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
