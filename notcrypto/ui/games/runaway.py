"""Runaway Button in a window: a big mint DECRYPT button that jumps away from the mouse."""

from __future__ import annotations

import random
import time

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from notcrypto.games.runaway import ARENA_H, ARENA_W, RunawayModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

HOP_MS = 250


class RunawayArena(QWidget):
    def __init__(self, game: "RunawayWidget", rng: random.Random | None) -> None:
        super().__init__()
        self.game = game
        self.model = RunawayModel(ARENA_W, ARENA_H, rng=rng)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(ARENA_W * 8, ARENA_H * 12)
        self._shown: QRect | None = None
        self._anim = QVariantAnimation(self, duration=HOP_MS)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.clock = time.monotonic

    # Grid <-> pixels --------------------------------------------------------
    def _cell(self) -> tuple[float, float]:
        return self.width() / ARENA_W, self.height() / ARENA_H

    def to_grid(self, pos: QPoint) -> tuple[int, int]:
        cw, ch = self._cell()
        return (min(ARENA_W - 1, max(0, int(pos.x() // cw))),
                min(ARENA_H - 1, max(0, int(pos.y() // ch))))

    def button_rect(self) -> QRect:
        cw, ch = self._cell()
        m = self.model
        return QRect(round(m.x * cw), round(m.y * ch), round(m.btn_w * cw), round(m.btn_h * ch))

    def shown_rect(self) -> QRect:
        if self._shown is None or self._anim.state() != QVariantAnimation.Running:
            return self.button_rect()
        return self._shown

    def _on_anim(self, value) -> None:
        self._shown = value
        self.update()

    def resizeEvent(self, event) -> None:
        self._anim.stop()
        super().resizeEvent(event)

    # Drawing ----------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["panel"]))
        p.drawRoundedRect(QRectF(self.rect()), 24, 24)
        r = QRectF(self.shown_rect())
        radius = r.height() / 3
        p.setBrush(QColor("#4fb89a"))
        p.drawRoundedRect(r.translated(0, 5), radius, radius)
        p.setBrush(QColor(COLORS["mint"]))
        p.drawRoundedRect(r, radius, radius)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(12, int(r.height() * 0.38)))
        p.setFont(font)
        p.setPen(QColor(COLORS["ink"]))
        p.drawText(r, Qt.AlignCenter, "DECRYPT")
        p.end()

    # Input ------------------------------------------------------------------
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.game.is_finished:
            return
        mx, my = self.to_grid(event.position().toPoint())
        now = self.clock()
        if self.model.near(mx, my) and not self.model.dizzy(now):
            start = self.shown_rect()
            self.model.flee(mx, my, now)
            self._anim.stop()
            self._anim.setStartValue(start)
            self._anim.setEndValue(self.button_rect())
            self._anim.start()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.game.is_finished or event.button() != Qt.LeftButton:
            return
        if self.model.hit(*self.to_grid(event.position().toPoint())):
            self.game.win()


class RunawayWidget(GameWidget):
    TITLE = "Runaway Button"
    INSTRUCTIONS = "Click DECRYPT. That's it. That's the whole game."
    TIME_LIMIT = 30

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        self._rng = rng
        super().__init__(progress_label, parent)

    def build(self, body: QVBoxLayout) -> None:
        self.arena = RunawayArena(self, self._rng)
        body.addWidget(self.arena, 1)
