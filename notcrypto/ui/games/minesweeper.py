"""Minesweeper in a window: square tiles in a lavender checkerboard that fill the space."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from notcrypto.games.minesweeper import NUMBER_COLORS, MinesweeperModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

HIDDEN = ("#7a6db5", "#6c5fa6")
HIDDEN_TOP = ("#8d81c4", "#7f73b6")   # a lighter top edge, so hidden tiles look raised
OPENED = ("#2f2848", "#29233f")
GAP = 2


class MineBoard(QWidget):
    def __init__(self, game: "MinesweeperWidget") -> None:
        super().__init__()
        self.game = game
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(24 * 20, 20 * 20)

    # Geometry ---------------------------------------------------------------
    def tile_px(self) -> int:
        m = self.game.model
        return max(1, min(self.width() // m.w, self.height() // m.h))

    def _origin(self) -> QPoint:
        m, t = self.game.model, self.tile_px()
        return QPoint((self.width() - t * m.w) // 2, (self.height() - t * m.h) // 2)

    def cell_rect(self, x: int, y: int) -> QRect:
        t, o = self.tile_px(), self._origin()
        return QRect(o.x() + x * t, o.y() + y * t, t, t)

    def cell_at(self, pos: QPoint) -> tuple[int, int] | None:
        m, t, o = self.game.model, self.tile_px(), self._origin()
        dx, dy = pos.x() - o.x(), pos.y() - o.y()
        if dx < 0 or dy < 0:
            return None
        x, y = dx // t, dy // t
        return (x, y) if x < m.w and y < m.h else None

    # Drawing ----------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        m = self.game.model
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.tile_px()
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(8, int(t * 0.55)))
        p.setFont(font)
        radius = max(2.0, t * 0.18)
        for y in range(m.h):
            for x in range(m.w):
                c = m.cell(x, y)
                odd = (x + y) % 2
                r = QRectF(self.cell_rect(x, y)).adjusted(GAP / 2, GAP / 2, -GAP / 2, -GAP / 2)
                p.setPen(Qt.NoPen)
                if c in ("hidden", "flag"):
                    p.setBrush(QColor(HIDDEN_TOP[odd]))
                    p.drawRoundedRect(r, radius, radius)
                    p.setBrush(QColor(HIDDEN[odd]))
                    p.drawRoundedRect(r.adjusted(0, t * 0.08, 0, 0), radius, radius)
                    if c == "flag":
                        p.setPen(QColor(COLORS["red"]))
                        p.drawText(r, Qt.AlignCenter, "⚑")
                    continue
                exploded = c == "mine" and m.exploded == (x, y)
                p.setBrush(QColor(COLORS["red"] if exploded else OPENED[odd]))
                p.drawRoundedRect(r, radius, radius)
                if c == "mine":
                    p.setPen(QColor(COLORS["butter"]))
                    p.drawText(r, Qt.AlignCenter, "✹")
                elif c != "0":
                    p.setPen(QColor(NUMBER_COLORS[int(c)]))
                    p.drawText(r, Qt.AlignCenter, c)
        p.end()

    # Input ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        cell = self.cell_at(event.position().toPoint())
        if cell is None or self.game.is_finished:
            return
        flag = event.button() == Qt.RightButton or (
            event.button() == Qt.LeftButton and event.modifiers() & Qt.ControlModifier)
        if flag:
            self.game.model.toggle_flag(*cell)
        elif event.button() == Qt.LeftButton:
            self.game.handle_result(self.game.model.reveal(*cell))
        self.update()
        self.game.update_counter()


class MinesweeperWidget(GameWidget):
    TITLE = "Minesweeper"
    INSTRUCTIONS = ("Left-click to dig, right-click (or Control-click) to flag. Click a number "
                    "that has enough flags around it to dig the rest. 99 mines. "
                    "One wrong move and you're out.")

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 boom_delay: float = 2.0, parent: QWidget | None = None) -> None:
        self.model = MinesweeperModel(rng=rng)
        self.boom_delay = boom_delay
        super().__init__(progress_label, parent)

    def build(self, body: QVBoxLayout) -> None:
        self.counter = QLabel(objectName="mine-counter", alignment=Qt.AlignCenter)
        self.counter.setStyleSheet(f"color: {COLORS['butter']}; font-size: 18px; font-weight: 800;")
        body.addWidget(self.counter)
        self.board = MineBoard(self)
        body.addWidget(self.board, 1)
        self.update_counter()

    def update_counter(self) -> None:
        self.counter.setText(f"💣 {self.model.mines_left} left")

    def handle_result(self, result: str) -> None:
        if result == "won":
            self.win()
        elif result == "boom":
            if self.boom_delay > 0:
                QTimer.singleShot(int(self.boom_delay * 1000), self, self.lose)
            else:
                self.lose()
