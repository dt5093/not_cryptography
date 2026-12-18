"""Color by Number in a window: square cells with their numbers, and a row of swatches."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.colorbynumber import PALETTE, PICTURES, UNPAINTED, ColorByNumberModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, text_font
from notcrypto.ui.vault import Button

EMPTY = ("#1d2724", "#18211e")
SWATCH = 44


def text_color(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return COLORS["ink"] if (r * 299 + g * 587 + b * 114) / 1000 > 140 else COLORS["text"]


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
        p.setFont(text_font(max(8, int(c * 0.52)), 500))
        for y in range(self.rows):
            for x in range(self.cols):
                r = QRectF(self.cell_rect(x, y)).adjusted(0.5, 0.5, -0.5, -0.5)
                painted = m.cells[y][x]
                p.setPen(Qt.NoPen)
                if painted == UNPAINTED:
                    p.setBrush(QColor(EMPTY[(x + y) % 2]))
                    p.drawRoundedRect(r, 2, 2)
                    p.setPen(QColor(COLORS["secondary"]))
                    p.drawText(r, Qt.AlignCenter, str(m.target[y][x]))
                else:
                    p.setBrush(QColor(PALETTE[painted]))
                    p.drawRoundedRect(r, 2, 2)
        p.end()

    def _paint_line(self, end: tuple[int, int]) -> None:
        start = self._last or end
        cells, color, changed = self.game.model.cells, self.game.selected, False
        steps = max(abs(end[0] - start[0]), abs(end[1] - start[1]), 1)
        for i in range(steps + 1):
            x = round(start[0] + (end[0] - start[0]) * i / steps)
            y = round(start[1] + (end[1] - start[1]) * i / steps)
            changed = changed or cells[y][x] != color
            self.game.model.paint(x, y, color)
        if changed:
            audio.play_sound("erase" if color == UNPAINTED else "paint")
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


class Swatch(QAbstractButton):
    """One color with its number. The chosen one gets a ring."""

    def __init__(self, index: int, color: str) -> None:
        super().__init__()
        self.setText(str(index))
        self.setObjectName(f"swatch-{index}")
        self.color, self.chosen = color, False
        self.setFixedHeight(SWATCH)
        self.setMinimumWidth(30)
        self.setMaximumWidth(SWATCH)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(text_font(16, 600))

    def sizeHint(self) -> QSize:
        return QSize(SWATCH, SWATCH)

    def set_chosen(self, chosen: bool) -> None:
        self.chosen = chosen
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.chosen:
            p.setPen(QPen(QColor(COLORS["text"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 5, 5)
        p.setPen(QPen(QColor(237, 241, 236, 56), 1))
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(r.adjusted(4.5, 4.5, -4.5, -4.5), 2, 2)
        p.setPen(QColor(text_color(self.color)))
        p.setFont(self.font())
        p.drawText(r, Qt.AlignCenter, self.text())
        p.end()


class ColorByNumberWidget(GameWidget):
    SIDE = "top"
    PANEL_MARGINS = (40, 34, 40, 28)
    STAGE_MARGINS = (28, 24, 28, 24)
    DIAL = (860, 120, 900, 0.36)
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

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        self.grid = PaintGrid(self)
        stage.addWidget(self.grid, 1)
        panel.addSpacing(30)         # clear of the Save button
        panel.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.swatches: list[Swatch] = []
        for i, color in enumerate(PALETTE):
            b = Swatch(i, color)
            b.clicked.connect(lambda _=False, i=i: self.pick(i))
            self.swatches.append(b)
            row.addWidget(b)
        row.addStretch(1)
        panel.addLayout(row)
        panel.addSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.eraser = Button("Eraser", "swatch-eraser", "outline", "eraser")
        self.eraser.clicked.connect(lambda: self.select(UNPAINTED))
        done = Button("Done", "done")
        done.clicked.connect(self._done)
        for b in (self.eraser, done):
            b.setFocusPolicy(Qt.NoFocus)
            row.addWidget(b, 1)
        panel.addLayout(row)

    def select(self, index: int) -> None:
        """Pick palette color `index`, or UNPAINTED for the eraser."""
        if index != UNPAINTED and not 0 <= index < len(PALETTE):
            return
        self.selected = index
        for i, b in enumerate(self.swatches):
            b.set_chosen(i == index)
        self.eraser.set_chosen(index == UNPAINTED)

    def pick(self, index: int) -> None:
        """You chose a color, by swatch or key (the Eraser button makes its own click)."""
        audio.play_sound("tick")
        self.select(index)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        plain = not event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier)
        if plain and event.text().isdigit():
            self.pick(int(event.text()))
        elif plain and event.text().lower() == "e":
            self.pick(UNPAINTED)
        else:
            super().keyPressEvent(event)

    def _done(self) -> None:
        self.win() if self.model.is_complete() else self.lose()
