"""Lotería in a window: the caller on the glass, your 5x4 tabla in the middle, and the
neighbors (Mateo, Don Chuy, Abuela) down the right with their boards and their chatter."""

from __future__ import annotations

import random
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QImage, QMouseEvent, QPainter, QPaintEvent,
                           QPen)
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.loteria import CARDS, COLS, ROWS, Board, Card, LoteriaGame, Opponent
from notcrypto.ui import motion
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, assets_dir, display_font, text_font
from notcrypto.ui.vault import Button

CALL_SECONDS = 3.0
FIRST_CALL_SECONDS = 1.5
FLIP_MS = 240
STOCK = "#fbf6e9"     # cream card stock
BEAN = "#6b2f22"
CARD_SHAPE = 380 / 557  # width over height, like the printed cards


# Drawing a card ---------------------------------------------------------------------

def card_art_path(number: int) -> Path:
    return assets_dir() / "loteria" / "cards" / f"{number:02d}.jpg"


@lru_cache(maxsize=60)
def _art(number: int) -> QImage:
    return QImage(str(card_art_path(number)))


@lru_cache(maxsize=240)
def _art_at(number: int, w: int, h: int) -> QImage:
    """The drawing filling w x h pixels, trimmed evenly where the shape differs."""
    art = _art(number)
    if art.isNull():
        return art
    big = art.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    return big.copy((big.width() - w) // 2, (big.height() - h) // 2, w, h)


NAME_MIN_PX = 8
NAME_MIN_SQUEEZE = 0.6


def name_font_for(card: Card, room: float, px: float,
                  spacing: float = 0.0) -> tuple[QFont, str, float]:
    """The card's name in heavy, narrow capitals, shrunk until it fits across `room` pixels. If
    even the smallest readable size is too wide, it also returns a sideways squeeze (1.0 =
    none) to draw it with."""
    text = card.name.upper()
    px = max(NAME_MIN_PX, int(px))
    while True:
        f = display_font(px, weight=900, width=75)
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
        width = QFontMetrics(f).horizontalAdvance(text)
        if width <= room:
            return f, text, 1.0
        squeeze = room / width
        if px <= NAME_MIN_PX and squeeze >= NAME_MIN_SQUEEZE or px <= 4:
            return f, text, max(NAME_MIN_SQUEEZE, squeeze)
        px -= 1


_name_font = lru_cache(maxsize=240)(name_font_for)


def bean_rect(card: QRect) -> QRectF:
    """Beans go in the top right corner, so they don't cover the picture."""
    w = card.width() * 0.28
    return QRectF(card.right() - w * 1.12, card.top() + w * 0.16, w, w * 0.74)


def paint_card(p: QPainter, rect: QRect, card_index: int, marked: bool) -> None:
    """A printed card: cream stock, our drawing in a thin ink frame, the number in the corner,
    and the name in capitals along the bottom."""
    card = CARDS[card_index]
    ink = QColor(COLORS["ink"])
    w, h = rect.width(), rect.height()
    z = w / 380
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(STOCK))
    p.drawRoundedRect(QRectF(rect), max(3, 14 * z), max(3, 14 * z))
    edge = max(4.0, 16 * z)
    strip = max(18.0, 66 * z)            # small cards get a taller strip, so you can read it
    art = QRectF(rect.x() + edge, rect.y() + edge, w - 2 * edge, h - edge - strip)
    ratio = p.device().devicePixelRatioF()
    drawing = _art_at(card.number, max(1, round(art.width() * ratio)),
                      max(1, round(art.height() * ratio)))
    p.drawImage(art, drawing)
    p.setPen(QPen(ink, max(1.0, 3 * z)))
    p.setBrush(Qt.NoBrush)
    p.drawRect(art)

    number_px = max(11.0, 34 * z)
    number_font = display_font(number_px, weight=900, width=75)
    box = QRectF(art.x(), art.y(), QFontMetrics(number_font).horizontalAdvance(str(card.number))
                 + number_px * 0.5, number_px * 1.2)
    p.fillRect(box.adjusted(.5, .5, 0, 0), QColor(STOCK))
    p.setPen(ink)
    p.setFont(number_font)
    p.drawText(box, Qt.AlignCenter, str(card.number))

    font, name, squeeze = _name_font(card, w - 2 * edge, strip * 0.66)
    p.setFont(font)
    p.save()
    p.translate(rect.x() + w / 2, art.bottom())
    p.scale(squeeze, 1.0)
    wide = w / squeeze
    p.drawText(QRectF(-wide / 2, 0, wide, strip), Qt.AlignCenter, name)
    p.restore()

    if marked:
        bean = bean_rect(rect)
        p.translate(bean.center())
        p.rotate(-24)
        p.setPen(QPen(QColor(STOCK), max(1.5, 2.5 * w / 106)))
        p.setBrush(QColor(BEAN))
        p.drawEllipse(QPointF(0, 0), bean.width() / 2 * .92, bean.height() / 2 * .92)
    p.restore()


class Tabla(QWidget):
    """Your board: 5 high, 4 across. Click a called card to drop a bean on it."""

    def __init__(self, game: "LoteriaWidget") -> None:
        super().__init__()
        self.game = game
        self.setMinimumSize(COLS * 56, ROWS * 62)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.NoFocus)

    def _cell_size(self) -> tuple[float, float, float, float]:
        # Cards keep their printed shape and stay centered.
        h = min(self.height() / ROWS, self.width() / COLS / CARD_SHAPE)
        w = h * CARD_SHAPE + 2
        return (self.width() - w * COLS) / 2, (self.height() - h * ROWS) / 2, w, h

    def cell_rect(self, row: int, col: int) -> QRect:
        x0, y0, w, h = self._cell_size()
        return QRectF(x0 + col * w, y0 + row * h, w, h).adjusted(4, 4, -4, -4).toRect()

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
        board = self.game.game.you
        for r in range(ROWS):
            for c in range(COLS):
                paint_card(p, self.cell_rect(r, c), board.cards[r][c], (r, c) in board.marked)
        p.end()


class CardView(QWidget):
    """The caller's card. A new one flips over as it's called."""

    def __init__(self) -> None:
        super().__init__()
        self.card_index: int | None = None
        self._showing: int | None = None      # what's on the visible side mid-flip
        self.setMinimumHeight(150)
        self.setMaximumHeight(250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._flip = QVariantAnimation(self, startValue=-1.0, endValue=1.0, duration=FLIP_MS)
        self._flip.setEasingCurve(QEasingCurve.InOutQuad)
        self._flip.valueChanged.connect(self._flipped)

    def show_card(self, card_index: int | None) -> None:
        if card_index == self.card_index:
            return
        self.card_index = card_index
        self._flip.stop()
        if motion.reduced() or not self.isVisible():
            self._showing = card_index
            self.update()
        else:
            self._flip.start()

    def _flipped(self, value) -> None:
        if float(value) >= 0:
            self._showing = self.card_index
        self.update()

    def card_rect(self) -> QRect:
        h = min(self.height(), int(self.width() / CARD_SHAPE))
        return QRect(0, (self.height() - h) // 2, int(h * CARD_SHAPE), h)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.card_rect()
        if self._flip.state() == QVariantAnimation.Running:
            turn = max(0.02, abs(float(self._flip.currentValue())))
            p.translate(rect.center().x(), 0)
            p.scale(turn, 1)
            p.translate(-rect.center().x(), 0)
        if self._showing is None:   # face down while shuffling
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(STOCK))
            p.drawRoundedRect(rect, 6, 6)
            inner = QRectF(rect).adjusted(7, 7, -7, -7)
            p.fillRect(inner, QColor(COLORS["red"]))
            p.setPen(QColor(STOCK))
            p.setFont(display_font(rect.width() * 0.19, weight=900, width=75))
            p.drawText(inner, Qt.AlignCenter, "LOTERÍA")
        else:
            paint_card(p, rect, self._showing, False)
        p.end()


class NeighborPanel(QWidget):
    """A neighbor's name, their boards in miniature (beans and all), and what they're saying."""

    def __init__(self, opponent: Opponent) -> None:
        super().__init__()
        self.opponent = opponent
        self.setFixedWidth(204)
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        o = self.opponent
        p.setFont(text_font(15, 600))
        p.setPen(QColor(COLORS["text"]))
        p.drawText(QRect(0, 0, self.width(), 22), Qt.AlignLeft | Qt.AlignVCenter, o.name)
        step = max(7, min(15, (self.height() - 30 - 46) // ROWS))
        x, y = 0, 30
        for b in o.boards:
            self._mini(p, b, x, y, step)
            x += COLS * step + 9
        if o.line:
            p.setFont(text_font(14))
            p.setPen(QColor(COLORS["secondary"]))
            top = y + ROWS * step + 6
            p.drawText(QRect(0, top, self.width(), self.height() - top),
                       Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, f"“{o.line}”")
        p.end()

    @staticmethod
    def _mini(p: QPainter, b: Board, x: int, y: int, step: int) -> None:
        p.setPen(Qt.NoPen)
        for r in range(ROWS):
            for c in range(COLS):
                p.setBrush(QColor(COLORS["butter"]) if (r, c) in b.marked
                           else QColor(237, 241, 236, 51))
                p.drawRoundedRect(QRectF(x + c * step, y + r * step, step - 2, step - 2), 1, 1)


class LoteriaWidget(GameWidget):
    TITLE = "Lotería"
    MUSIC = "loteria"
    INSTRUCTIONS = ("Click each called card on your tabla before the next one is called, or "
                    "you lose. Get a row, a column or the four corners, then shout. "
                    "If a neighbor beats you, a new round is dealt.")
    PANEL_MARGINS = (36, 44, 36, 32)
    STAGE_MARGINS = (32, 28, 24, 28)

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        self.game = LoteriaGame(rng=rng)
        self._since_call = CALL_SECONDS - FIRST_CALL_SECONDS
        super().__init__(progress_label, parent)

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        panel.addSpacing(16)
        self.caller_card = CardView()
        panel.addWidget(self.caller_card, 1)
        panel.addSpacing(12)
        self.riddle = self.label("", "loteria-riddle", px=15)
        panel.addWidget(self.riddle)
        panel.addSpacing(6)
        self.round_label = self.label("", "loteria-round", px=15, color="secondary")
        panel.addWidget(self.round_label)
        self.message = self.label("", "loteria-message", px=15, color="butter")
        self.message.hide()
        panel.addWidget(self.message)
        panel.addSpacing(14)
        panel.addStretch(0)
        shout = Button("¡Lotería!", "loteria-shout")
        shout.setFocusPolicy(Qt.NoFocus)
        shout.clicked.connect(self.shout)
        panel.addWidget(shout)

        row = QHBoxLayout()
        row.setSpacing(20)
        stage.addLayout(row, 1)
        self.tabla = Tabla(self)
        row.addWidget(self.tabla, 1)
        side = QVBoxLayout()
        side.setContentsMargins(0, 44, 0, 0)      # below the sound button
        side.setSpacing(12)
        self.neighbor_panels = [NeighborPanel(o) for o in self.game.opponents]
        for neighbor in self.neighbor_panels:
            side.addWidget(neighbor, 1)
        row.addLayout(side)
        self.refresh()

    def refresh(self) -> None:
        g = self.game
        self.round_label.setText(f"Round {g.round}, call {len(g.called)}")
        self.caller_card.show_card(g.current)
        self.riddle.setText("Shuffling…" if g.current is None else CARDS[g.current].riddle)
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

    def _say(self, text: str) -> None:
        self.message.setText(text)
        self.message.show()

    def _call(self) -> None:
        missed_card = self.game.current
        result = self.game.call()
        if result == "missed":
            self._say(f"You missed {CARDS[missed_card].name}!")
            self.lose()
            return
        if result == "empty":
            self._new_round("Out of cards.")
            return
        if len(self.game.called) > 1:
            self.message.hide()
        self.refresh()
        audio.play_sound("flip")
        audio.call_card(CARDS[self.game.current].number)

    def _neighbor_wins(self, o: Opponent) -> None:
        self._new_round(f"{o.name}: ¡Lotería! New round.")
        audio.call_card(audio.SHOUT)

    def _new_round(self, text: str) -> None:
        self.game.new_round()
        audio.play_sound("shuffle")
        self._since_call = CALL_SECONDS - FIRST_CALL_SECONDS
        self._say(text)
        self.refresh()

    def mark(self, row: int, col: int) -> None:
        if self.is_finished:
            return
        had_bean = (row, col) in self.game.you.marked
        if not self.game.mark(row, col):
            audio.play_sound("nope")
        elif not had_bean:
            audio.play_sound("bean")
            self.tabla.update()

    def shout(self) -> None:
        if self.is_finished:
            return
        if self.game.you_have_line():
            self._say("¡Lotería! Abuela is impressed.")
            self.win()
        else:
            self._say("That's not a line. Abuela shakes her head.")
            self.lose()
