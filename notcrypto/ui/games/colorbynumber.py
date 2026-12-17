"""Color by Number in a window: square cells with their numbers, a row of round swatches."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from notcrypto.games.colorbynumber import PALETTE, PICTURES, UNPAINTED, ColorByNumberModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

EMPTY = ("#3a3356", "#342e4e")


def text_color(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return COLORS["ink"] if (r * 299 + g * 587 + b * 114) / 1000 > 140 else "#f0eaff"


class PaintGrid(QWidget):
    def __init__(self, game: "ColorByNumberWidget") -> None:
        super().__init__()
        self.game = game
        self.rows = len(game.model.target)
        self.cols = len(game.model.target[0])
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(self.cols * 14, self.rows * 14)
        self._last: tuple[int, int] | None = None

    def _cell_px(self) -> int:
        return max(1, min(self.width() // self.cols, self.height() // self.rows))

    def _origin(self) -> QPoint:
        c = self._cell_px()
        return QPoint((self.width() - c * self.cols) // 2, (self.height() - c * self.rows) // 2)

    def cell_rect(self, x: int, y: int) -> QRect:
        c, o = self._cell_px(), self._origin()
        return QRect(o.x() + x * c, o.y() + y * c, c, c)

    def cell_at(self, pos: QPoint) -> tuple[int, int] | None:
        c, o = self._cell_px(), self._origin()
        dx, dy = pos.x() - o.x(), pos.y() - o.y()
        if dx < 0 or dy < 0:
            return None
        x, y = dx // c, dy // c
        return (x, y) if x < self.cols and y < self.rows else None

    def paintEvent(self, event: QPaintEvent) -> None:
        m = self.game.model
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self._cell_px()
        font = QFont(self.font())
        font.setPixelSize(max(7, int(c * 0.5)))
        p.setFont(font)
        for y in range(self.rows):
            for x in range(self.cols):
                r = QRectF(self.cell_rect(x, y)).adjusted(0.5, 0.5, -0.5, -0.5)
                painted = m.cells[y][x]
                p.setPen(Qt.NoPen)
                if painted == UNPAINTED:
                    p.setBrush(QColor(EMPTY[(x + y) % 2]))
                    p.drawRoundedRect(r, c * 0.2, c * 0.2)
                    p.setPen(QColor(COLORS["lavender"]))
                    p.drawText(r, Qt.AlignCenter, str(m.target[y][x]))
                else:
                    p.setBrush(QColor(PALETTE[painted]))
                    p.drawRoundedRect(r, c * 0.2, c * 0.2)
        p.end()

    def _paint_line(self, end: tuple[int, int]) -> None:
        start = self._last or end
        steps = max(abs(end[0] - start[0]), abs(end[1] - start[1]), 1)
        for i in range(steps + 1):
            x = round(start[0] + (end[0] - start[0]) * i / steps)
            y = round(start[1] + (end[1] - start[1]) * i / steps)
            self.game.model.paint(x, y, self.game.selected)
        self._last = end
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        cell = self.cell_at(event.position().toPoint())
        if event.button() == Qt.LeftButton and cell and not self.game.is_finished:
            self._last = None
            self._paint_line(cell)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._last is None or self.game.is_finished:
            return
        cell = self.cell_at(event.position().toPoint())
        if cell:
            self._paint_line(cell)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._last = None


class ColorByNumberWidget(GameWidget):
    TITLE = "Color by Number"
    INSTRUCTIONS = ("Pick a color (click a swatch or press 0-9), then click or drag to paint. "
                    "Eraser (or E) un-paints. Press Done when every cell is correct. Every. Cell.")
    TIME_LIMIT = None

    def __init__(self, progress_label: str = "", picture: list[list[int]] | None = None,
                 rng: random.Random | None = None, parent: QWidget | None = None) -> None:
        if picture is None:
            picture = (rng or random.Random()).choice(list(PICTURES.values()))
        self.model = ColorByNumberModel(picture)
        self.selected = 0
        super().__init__(progress_label, parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.select(0)

    def build(self, body: QVBoxLayout) -> None:
        self.grid = PaintGrid(self)
        body.addWidget(self.grid, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.swatches: list[QPushButton] = []
        for i, color in enumerate(PALETTE):
            b = QPushButton(str(i), objectName=f"swatch-{i}")
            b.setFixedSize(46, 46)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, i=i: self.select(i))
            self.swatches.append(b)
            row.addWidget(b)
        row.addSpacing(12)
        self.eraser = QPushButton("Eraser", objectName="swatch-eraser")
        self.eraser.setFixedHeight(46)
        self.eraser.setFocusPolicy(Qt.NoFocus)
        self.eraser.clicked.connect(lambda: self.select(UNPAINTED))
        row.addWidget(self.eraser)
        row.addSpacing(24)
        done = QPushButton("Done", objectName="done")
        done.setProperty("kind", "pink")
        done.setFocusPolicy(Qt.NoFocus)
        done.clicked.connect(self._done)
        row.addWidget(done)
        row.addStretch(1)
        body.addLayout(row)

    def select(self, index: int) -> None:
        """Pick palette color `index`, or UNPAINTED for the eraser."""
        if index != UNPAINTED and not 0 <= index < len(PALETTE):
            return
        self.selected = index
        for i, b in enumerate(self.swatches):
            ring = COLORS["butter"] if i == index else "#5a5478"
            b.setStyleSheet(
                f"background: {PALETTE[i]}; color: {text_color(PALETTE[i])}; border-radius: 23px;"
                f" border: 4px solid {ring}; padding: 0; font-weight: 800;")
        ring = COLORS["butter"] if index == UNPAINTED else "#5a5478"
        self.eraser.setStyleSheet(
            f"background: {EMPTY[0]}; color: {COLORS['lavender']}; border-radius: 23px;"
            f" border: 4px solid {ring}; padding: 0 16px; font-weight: 800;")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        plain = not event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier)
        if plain and event.text().isdigit():
            self.select(int(event.text()))
        elif plain and event.text().lower() == "e":
            self.select(UNPAINTED)
        else:
            super().keyPressEvent(event)

    def _done(self) -> None:
        self.win() if self.model.is_complete() else self.lose()
