"""The on-screen piano: a real keyboard drawn in the window. Click the keys or type them."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPaintEvent,
                           QPen)
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.piano import KEYMAP, MELODIES, Melody, PianoModel, key_letters
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, display_font, mono_font
from notcrypto.ui.vault import Button, Segments

WHITE = ["a", "s", "d", "f", "g", "h", "j", "k", "l", ";"]
BLACK_AFTER = {"a": "w", "s": "e", "f": "t", "g": "y", "h": "u", "k": "o", "l": "p"}
BOOT_LINES = [
    "Locating keyboard...",
    "Keyboard located (it was under the couch).",
    "Tuning 17 keys by ear. We do not have ears.",
    "Loading cryptic_hint.dat...",
    "Keyboard ready. Good luck. You'll need it.",
]
LIGHT_MS = 200
MERCY_TITLE = "Mercy sheet: solve the riddle, find its tune below, type the letters."


def mercy_text() -> str:
    width = max(len(m.name) for m in MELODIES) + 3
    rows = [f"{(m.name + ' ').ljust(width, '.')} {key_letters(m.notes)}" for m in MELODIES]
    return MERCY_TITLE + "\n\n" + "\n".join(rows)


def _key_shape(r: QRectF, radius: float) -> QPainterPath:
    """A piano key: square at the top, rounded at the bottom."""
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    path.addRoundedRect(r, radius, radius)
    path.addRect(r.adjusted(0, 0, 0, -2 * radius))
    return path.simplified()


class PianoKeys(QWidget):
    def __init__(self, game: "PianoWidget") -> None:
        super().__init__()
        self.game = game
        self.lit: str | None = None
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(400, 160)

    def _keyboard_rect(self) -> QRect:
        # Fill the width, but keep a piano-ish shape: 2.7 to 5 times as wide as tall.
        w = min(self.width(), int(self.height() * 5))
        h = min(self.height(), int(w / 2.7))
        return QRect((self.width() - w) // 2, 0, w, h)

    def key_rect(self, letter: str) -> QRect:
        kb = self._keyboard_rect()
        white_w = kb.width() / len(WHITE)
        if letter in WHITE:
            i = WHITE.index(letter)
            return QRect(int(kb.x() + i * white_w), kb.y(), int(white_w), kb.height())
        for white, black in BLACK_AFTER.items():
            if black == letter:
                i = WHITE.index(white)
                bw = white_w * 0.6
                return QRect(int(kb.x() + (i + 1) * white_w - bw / 2), kb.y(),
                             int(bw), int(kb.height() * 0.6))
        raise KeyError(letter)

    def letter_at(self, pos: QPoint) -> str | None:
        for letter in BLACK_AFTER.values():  # black keys sit on top
            if self.key_rect(letter).contains(pos):
                return letter
        for letter in WHITE:
            if self.key_rect(letter).contains(pos):
                return letter
        return None

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for letter in WHITE:
            r = QRectF(self.key_rect(letter)).adjusted(2, 0, -2, 0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["pink"] if letter == self.lit else COLORS["text"]))
            p.drawPath(_key_shape(r, 6))
            p.setPen(QColor(COLORS["ink"]))
            p.setFont(display_font(min(24, r.width() * 0.24), weight=700))
            p.drawText(r.adjusted(0, 0, 0, -min(18, r.height() * .06)),
                       Qt.AlignHCenter | Qt.AlignBottom, letter.upper())
        for letter in BLACK_AFTER.values():
            r = QRectF(self.key_rect(letter))
            lit = letter == self.lit
            p.setPen(QPen(QColor(COLORS["bg"]), 1))
            p.setBrush(QColor(COLORS["pink"] if lit else COLORS["raised"]))
            p.drawPath(_key_shape(r, 5))
            p.setPen(QColor(COLORS["ink"] if lit else COLORS["text"]))
            p.setFont(display_font(min(19, r.width() * 0.32), weight=700))
            p.drawText(r.adjusted(0, 0, 0, -min(14, r.height() * .07)),
                       Qt.AlignHCenter | Qt.AlignBottom, letter.upper())
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        letter = self.letter_at(event.position().toPoint())
        if letter:
            self.game.play(letter)


class PianoWidget(GameWidget):
    SIDE = "top"
    PANEL_MARGINS = (40, 44, 40, 30)
    STAGE_MARGINS = (40, 28, 40, 36)
    DIAL = (860, 160, 900, 0.36)
    TITLE = "On-Screen Piano"
    INSTRUCTIONS = ("Play the mystery melody: click the keys or type their letters. "
                    "One wrong note and it's from the top.")
    TIME_LIMIT = None
    MUSIC_LEVEL = 0.0  # music pauses: you need to hear the notes

    def __init__(self, progress_label: str = "", melody: Melody | None = None,
                 rng: random.Random | None = None, boot_seconds: float = 2.0,
                 parent: QWidget | None = None) -> None:
        self.model = PianoModel(melody or (rng or random.Random()).choice(MELODIES))
        self.boot_seconds = boot_seconds
        self.booted = False
        self._boot_step = 0
        super().__init__(progress_label, parent)
        self.setFocusPolicy(Qt.StrongFocus)
        if boot_seconds <= 0:
            self._boot_step = len(BOOT_LINES)
            self._finish_boot()
        else:
            QTimer.singleShot(int(boot_seconds * 1000 / len(BOOT_LINES)), self, self._boot_tick)

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        self.boot = self.label("\n".join([" "] * len(BOOT_LINES)), "piano-boot", px=13,
                               color="secondary", maker=mono_font)
        panel.addWidget(self.boot)
        self.hint_title = self.label("Hint", px=15, color="secondary")
        panel.addWidget(self.hint_title)
        panel.addSpacing(8)
        self.hint = self.label("", "piano-hint", px=22, maker=display_font, weight=600, width=100)
        panel.addWidget(self.hint)
        panel.addSpacing(20)
        panel.addStretch(1)
        self.mercy = Button("Mercy sheet", "piano-mercy", "outline", "notes", height=48)
        self.mercy.setFocusPolicy(Qt.NoFocus)
        self.mercy.clicked.connect(self.toggle_mercy)
        panel.addWidget(self.mercy, 0, Qt.AlignLeft)

        self.sheet = self.label(mercy_text(), "piano-sheet", px=13, maker=mono_font, wrap=False)
        self.sheet.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.sheet.setContentsMargins(0, 0, 0, 18)
        self.sheet.hide()
        stage.addWidget(self.sheet)
        row = QHBoxLayout()
        row.setSpacing(20)
        self.segments = Segments(len(self.model.melody.notes), 0)
        row.addWidget(self.segments, 1)
        self.status = self.label("", "piano-status", px=15, color="secondary", wrap=False)
        row.addWidget(self.status)
        stage.addLayout(row)
        stage.addSpacing(16)
        self.keys = PianoKeys(self)
        stage.addWidget(self.keys, 1)
        self._show_hint(False)

    def _show_hint(self, show: bool) -> None:
        self.boot.setVisible(not show)
        self.hint_title.setVisible(show)
        self.hint.setVisible(show)
        self.mercy.setVisible(show)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.setFocus()

    def toggle_mercy(self) -> None:
        showing = not self.sheet.isVisible()
        self.sheet.setVisible(showing)
        self.mercy.setText("Hide mercy sheet" if showing else "Mercy sheet")
        self.setFocus()

    def _boot_tick(self) -> None:
        self._boot_step += 1
        shown = BOOT_LINES[: self._boot_step]
        self.boot.setText("\n".join(shown + [" "] * (len(BOOT_LINES) - len(shown))))
        if self._boot_step >= len(BOOT_LINES):
            self._finish_boot()
        else:
            QTimer.singleShot(int(self.boot_seconds * 1000 / len(BOOT_LINES)), self, self._boot_tick)

    def _finish_boot(self) -> None:
        self.booted = True
        self.hint.setText(self.model.melody.hint)
        self._show_hint(True)
        self._status("")

    def _status(self, message: str) -> None:
        self.segments.show_progress(self.model.progress)
        self.status.setText(message)

    def play(self, letter: str) -> None:
        if not self.booted or self.is_finished or letter not in KEYMAP:
            return
        note = KEYMAP[letter]
        audio.play_note(note)
        self.keys.lit = letter
        self.keys.update()
        QTimer.singleShot(LIGHT_MS, self, self._unlight)
        result = self.model.press(note)
        if result == "done":
            self.win()
        elif result == "wrong":
            self._status("Wrong. From the top.")
        else:
            self._status(note)

    def _unlight(self) -> None:
        self.keys.lit = None
        self.keys.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        letter = event.text().lower()
        if letter in KEYMAP and not event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
            self.play(letter)
        else:
            super().keyPressEvent(event)
