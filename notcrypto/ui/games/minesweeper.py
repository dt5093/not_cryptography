"""Minesweeper in a window: square tiles in a quiet checkerboard that fill the space."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.minesweeper import NUMBER_COLORS, MinesweeperModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, display_font

HIDDEN = ("#44554e", "#3d4d47")
HIDDEN_TOP = ("#5a6d65", "#53655d")   # a lighter top edge, so hidden tiles look raised
OPENED = ("#1a2320", "#161e1b")
GAP = 2
PATCH = 5      # opening at least this many squares at once sounds like a patch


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
        p.setFont(display_font(max(9, int(t * 0.56)), weight=700, width=100))
        radius = 2.0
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
                    p.drawRoundedRect(r.adjusted(0, 1.5, 0, 0), radius, radius)
                    if c == "flag":
                        self._flag(p, r)
                    continue
                exploded = c == "mine" and m.exploded == (x, y)
                p.setBrush(QColor(COLORS["red"] if exploded else OPENED[odd]))
                p.drawRoundedRect(r, radius, radius)
                if c == "mine":
                    self._mine(p, r, QColor(COLORS["ink"] if exploded else COLORS["red"]))
                elif c != "0":
                    p.setPen(QColor(NUMBER_COLORS[int(c)]))
                    p.drawText(r, Qt.AlignCenter, c)
        p.end()

    @staticmethod
    def _flag(p: QPainter, r: QRectF) -> None:
        s, o = r.width() / 24, r.topLeft()
        p.setPen(QPen(QColor(COLORS["text"]), max(1.2, 1.8 * s), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(o + QPointF(8, 5) * s, o + QPointF(8, 20) * s)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["pink"]))
        p.drawPolygon([o + QPointF(8, 4.5) * s, o + QPointF(18.5, 9) * s, o + QPointF(8, 13.5) * s])

    @staticmethod
    def _mine(p: QPainter, r: QRectF, color: QColor) -> None:
        c, q = r.center(), r.width() / 24
        p.setPen(QPen(color, max(1.2, 2 * q), Qt.SolidLine, Qt.RoundCap))
        for dx, dy in ((8.5, 0), (0, 8.5), (6, 6), (6, -6)):
            p.drawLine(c - QPointF(dx, dy) * q, c + QPointF(dx, dy) * q)
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(c, 5.8 * q, 5.8 * q)

    # Input ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        cell = self.cell_at(event.position().toPoint())
        if cell is None or self.game.is_finished:
            return
        flag = event.button() == Qt.RightButton or (
            event.button() == Qt.LeftButton and event.modifiers() & Qt.ControlModifier)
        m = self.game.model
        if flag:
            before = m.mines_left
            m.toggle_flag(*cell)
            if m.mines_left != before:
                audio.play_sound("flag" if m.mines_left < before else "unflag")
        elif event.button() == Qt.LeftButton and m.exploded is None:
            before = sum(map(sum, m.revealed))
            result = m.reveal(*cell)
            opened = sum(map(sum, m.revealed)) - before
            if result == "boom":
                audio.play_sound("boom")
            elif opened:
                audio.play_sound("patch" if opened >= PATCH else "dig")
            self.game.handle_result(result)
        self.update()
        self.game.update_counter()


class MinesweeperWidget(GameWidget):
    STAGE_MARGINS = (24, 60, 24, 60)
    TITLE = "Minesweeper"
    INSTRUCTIONS = ("Left-click to dig, right-click (or Control-click) to flag. Click a number "
                    "that has enough flags around it to dig the rest. 99 mines. "
                    "One wrong move and you're out.")

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 boom_delay: float = 2.0, parent: QWidget | None = None) -> None:
        self.model = MinesweeperModel(rng=rng)
        self.boom_delay = boom_delay
        super().__init__(progress_label, parent)

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        panel.addStretch(1)
        self.counter = self.label("", "mine-counter", px=24, color="butter", maker=display_font,
                                  weight=700)
        panel.addWidget(self.counter)
        self.board = MineBoard(self)
        stage.addWidget(self.board, 1)
        self.update_counter()

    def update_counter(self) -> None:
        self.counter.setText(f"{self.model.mines_left} left")

    def handle_result(self, result: str) -> None:
        if result == "won":
            self.win()
        elif result == "boom":
            if self.boom_delay > 0:
                QTimer.singleShot(int(self.boom_delay * 1000), self, self.lose)
            else:
                self.lose()
