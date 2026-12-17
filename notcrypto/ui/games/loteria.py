"""Lotería in a window: the caller on the left, your 5x4 tabla in the middle, and the
neighbors (Mateo, Don Chuy, Abuela) down the right with their boards and their chatter."""

from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPaintEvent,
                           QPen)
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from notcrypto.games.loteria import CARDS, COLS, ROWS, Board, Card, LoteriaGame, Opponent
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

CALL_SECONDS = 3.0
FIRST_CALL_SECONDS = 1.5
CARD_BG = "#fff4dc"
BEAN = "#7a4a2a"


def _emoji_font(base: QFont, px: int) -> QFont:
    f = QFont(base)
    f.setPixelSize(max(8, px))
    return f


class Tabla(QWidget):
    """Your board: 5 high, 4 across. Click a called card to drop a bean on it."""

    def __init__(self, game: "LoteriaWidget") -> None:
        super().__init__()
        self.game = game
        self.setMinimumSize(COLS * 56, ROWS * 62)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.NoFocus)

    def _cell_size(self) -> tuple[float, float, float, float]:
        # Cards keep a playing-card shape (taller than wide) and stay centered.
        h = self.height() / ROWS
        w = min(self.width() / COLS, h * 0.82)
        x0 = (self.width() - w * COLS) / 2
        return x0, 0.0, w, h

    def cell_rect(self, row: int, col: int) -> QRect:
        x0, y0, w, h = self._cell_size()
        return QRectF(x0 + col * w, y0 + row * h, w, h).adjusted(3, 3, -3, -3).toRect()

    def cell_at(self, pos: QPointF) -> tuple[int, int] | None:
        for r in range(ROWS):
            for c in range(COLS):
                if self.cell_rect(r, c).contains(pos.toPoint()):
                    return (r, c)
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        cell = self.cell_at(event.position())
        if cell is not None and event.button() == Qt.LeftButton:
            self.game.mark(*cell)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        board = self.game.game.you
        for r in range(ROWS):
            for c in range(COLS):
                paint_card(p, self.cell_rect(r, c), board.cards[r][c], (r, c) in board.marked,
                           self.font())
        p.end()


NAME_MIN_PX = 7
NAME_MIN_SQUEEZE = 0.6


def name_font_for(card: Card, rect: QRect, base: QFont) -> tuple[QFont, str, float]:
    """The card's name in capitals, bold, shrunk until it fits across the card. If even the
    smallest readable size is too wide (fonts on Windows run wider), it also returns a
    sideways squeeze (1.0 = none) to draw it with."""
    text = card.name.upper()
    room = rect.width() - 8
    f = QFont(base)
    f.setBold(True)
    px = max(NAME_MIN_PX, min(14, rect.width() // 7))
    while True:
        f.setPixelSize(px)
        width = QFontMetrics(f).horizontalAdvance(text)
        if width <= room:
            return f, text, 1.0
        squeeze = room / width
        if px <= NAME_MIN_PX and squeeze >= NAME_MIN_SQUEEZE or px <= 5:
            return f, text, max(NAME_MIN_SQUEEZE, squeeze)
        px -= 1


def paint_card(p: QPainter, rect: QRect, card_index: int, marked: bool, base: QFont) -> None:
    """A printed-card look: white card stock, a bold colored panel in a thin black frame,
    the number in the corner, our picture, and the name in capitals along the bottom."""
    card = CARDS[card_index]
    ink = QColor(COLORS["ink"])
    p.setPen(QPen(ink, 1.5))
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(rect, 5, 5)
    m = max(3, rect.width() // 14)
    panel = rect.adjusted(m, m, -m, -m)
    p.setPen(QPen(ink, 1.2))
    p.setBrush(QColor(card.color))
    p.drawRect(panel)

    num = QFont(base)
    num.setBold(True)
    num.setPixelSize(max(8, panel.width() // 8))
    p.setFont(num)
    p.setPen(ink)
    p.drawText(panel.adjusted(3, 1, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(card.number))

    name_font, name, squeeze = name_font_for(card, panel, base)
    name_h = QFontMetrics(name_font).height() + 2
    art = panel.adjusted(2, name_h // 2 + 2, -2, -name_h - 1)
    p.setFont(_emoji_font(base, int(min(art.width(), art.height()) * 0.72)))
    p.drawText(art, Qt.AlignCenter, card.picture)
    p.setFont(name_font)
    p.setPen(ink)
    p.save()
    p.translate(panel.center().x(), panel.bottom() - name_h)
    p.scale(squeeze, 1.0)
    wide = panel.width() / squeeze
    p.drawText(QRectF(-wide / 2, 0, wide, name_h), Qt.AlignCenter, name)
    p.restore()

    if marked:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(BEAN))
        r = min(rect.width(), rect.height()) * 0.17
        p.drawEllipse(QPointF(rect.center()), r * 1.25, r)


class CardView(QWidget):
    """The caller's card, drawn big in the same printed-card style."""

    def __init__(self) -> None:
        super().__init__()
        self.card_index: int | None = None
        self.setFixedSize(150, 200)

    def show_card(self, card_index: int | None) -> None:
        self.card_index = card_index
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        if self.card_index is None:   # face down while shuffling
            p.setPen(QPen(QColor(COLORS["ink"]), 2))
            p.setBrush(QColor(COLORS["red"]))
            p.drawRoundedRect(rect, 8, 8)
            f = QFont(self.font())
            f.setBold(True)
            f.setPixelSize(22)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(rect, Qt.AlignCenter, "LOTERÍA")
        else:
            paint_card(p, rect, self.card_index, False, self.font())
        p.end()


class NeighborPanel(QWidget):
    """A neighbor's name, their boards in miniature (beans and all), and their speech bubble."""

    def __init__(self, opponent: Opponent) -> None:
        super().__init__()
        self.opponent = opponent
        self.setMinimumSize(190, 96)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        o = self.opponent
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["panel"]))
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 12, 12)
        f = QFont(self.font())
        f.setBold(True)
        f.setPixelSize(14)
        p.setFont(f)
        p.setPen(QColor(COLORS["butter"]))
        p.drawText(QRect(10, 6, self.width() - 20, 18), Qt.AlignLeft | Qt.AlignVCenter, o.name)
        # Mini boards side by side.
        n = len(o.boards)
        cell = int(min(14, (self.width() - 20 - 8 * (n - 1)) / (n * COLS),
                       (self.height() - 28 - 30) / ROWS))
        cell = max(5, cell)
        y = 28
        x = 10
        for b in o.boards:
            self._mini(p, b, x, y, cell)
            x += COLS * cell + 8
        # Speech bubble.
        if o.line:
            f.setBold(False)
            f.setItalic(True)
            f.setPixelSize(12)
            p.setFont(f)
            p.setPen(QColor(COLORS["pink"]))
            p.drawText(QRect(10, y + ROWS * cell + 4, self.width() - 20,
                             self.height() - (y + ROWS * cell + 6)),
                       Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, f"“{o.line}”")
        p.end()

    @staticmethod
    def _mini(p: QPainter, b: Board, x: int, y: int, cell: int) -> None:
        for r in range(ROWS):
            for c in range(COLS):
                p.setBrush(QColor(BEAN if (r, c) in b.marked else CARD_BG))
                p.setPen(QPen(QColor(COLORS["ink"]), 1))
                p.drawRect(x + c * cell, y + r * cell, cell - 1, cell - 1)


class LoteriaWidget(GameWidget):
    TITLE = "Lotería"
    MUSIC = "loteria"
    INSTRUCTIONS = ("Click each called card on your tabla before the next one is called, or "
                    "you lose. Get a row, a column or the four corners, then shout ¡Lotería! "
                    "If a neighbor beats you, a new round is dealt.")

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        self.game = LoteriaGame(rng=rng)
        self._since_call = CALL_SECONDS - FIRST_CALL_SECONDS
        super().__init__(progress_label, parent)

    def build(self, body: QVBoxLayout) -> None:
        row = QHBoxLayout()
        row.setSpacing(16)
        body.addLayout(row, 1)

        caller = QVBoxLayout()
        caller.setSpacing(6)
        self.round_label = QLabel(objectName="loteria-round", alignment=Qt.AlignCenter)
        caller.addWidget(self.round_label)
        self.caller_card = CardView()
        caller.addWidget(self.caller_card, 0, Qt.AlignHCenter)
        self.name = QLabel(objectName="loteria-name", alignment=Qt.AlignCenter)
        self.name.setStyleSheet(f"color: {COLORS['butter']}; font-size: 20px; font-weight: 800;")
        caller.addWidget(self.name)
        self.riddle = QLabel(objectName="loteria-riddle", alignment=Qt.AlignCenter, wordWrap=True)
        self.riddle.setStyleSheet("font-style: italic;")
        caller.addWidget(self.riddle)
        caller.addStretch(1)
        self.message = QLabel(objectName="loteria-message", alignment=Qt.AlignCenter,
                              wordWrap=True)
        self.message.setStyleSheet(f"color: {COLORS['pink']};")
        caller.addWidget(self.message)
        shout = QPushButton("¡Lotería!", objectName="loteria-shout")
        shout.setFocusPolicy(Qt.NoFocus)
        shout.setStyleSheet(f"background: {COLORS['red']}; color: white; font-size: 20px;")
        shout.clicked.connect(self.shout)
        caller.addWidget(shout)
        left = QWidget()
        left.setLayout(caller)
        left.setFixedWidth(200)
        row.addWidget(left)

        self.tabla = Tabla(self)
        row.addWidget(self.tabla, 1)

        side = QVBoxLayout()
        side.setSpacing(8)
        self.neighbor_panels = [NeighborPanel(o) for o in self.game.opponents]
        for panel in self.neighbor_panels:
            side.addWidget(panel, 1)
        row.addLayout(side)
        self.refresh()

    def refresh(self) -> None:
        g = self.game
        self.round_label.setText(f"Round {g.round}  ·  call {len(g.called)}")
        self.caller_card.show_card(g.current)
        if g.current is None:
            self.name.setText("Shuffling…")
            self.riddle.setText("")
        else:
            card = CARDS[g.current]
            self.name.setText(card.name)
            self.riddle.setText(card.riddle)
        self.tabla.update()
        for panel in self.neighbor_panels:
            panel.update()

    # Play ---------------------------------------------------------------------
    def advance(self, dt: float) -> None:
        super().advance(dt)
        if self.is_finished or self.paused:
            return
        self._since_call += dt
        winners = [o for o in self.game.opponent_winners() if o.shout_delay <= self._since_call]
        if winners:
            self._neighbor_wins(min(winners, key=lambda o: o.shout_delay))
            return
        if self._since_call >= CALL_SECONDS:
            self._since_call = 0.0
            self._call()

    def _call(self) -> None:
        missed_card = self.game.current
        result = self.game.call()
        if result == "missed":
            self.message.setText(f"You missed {CARDS[missed_card].name}!")
            self.lose()
            return
        if result == "empty":
            self._new_round("Out of cards.")
            return
        self.refresh()

    def _neighbor_wins(self, o: Opponent) -> None:
        self._new_round(f"{o.name}: ¡LOTERÍA! New round.")

    def _new_round(self, text: str) -> None:
        self.game.new_round()
        self._since_call = CALL_SECONDS - FIRST_CALL_SECONDS
        self.message.setText(text)
        self.refresh()

    def mark(self, row: int, col: int) -> None:
        if self.is_finished:
            return
        if self.game.mark(row, col):
            self.tabla.update()

    def shout(self) -> None:
        if self.is_finished:
            return
        if self.game.you_have_line():
            self.message.setText("¡LOTERÍA! Abuela is impressed.")
            self.win()
        else:
            self.message.setText("That's not a line. Abuela shakes her head.")
            self.lose()
