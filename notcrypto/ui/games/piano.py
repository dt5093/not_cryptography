"""The on-screen piano: a real keyboard drawn in the window. Click the keys or type them."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.piano import (KEYMAP, MELODIES, Melody, PianoModel, key_letters,
                                   note_freq)
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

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


class PianoKeys(QWidget):
    def __init__(self, game: "PianoWidget") -> None:
        super().__init__()
        self.game = game
        self.lit: str | None = None
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(400, 160)

    def _keyboard_rect(self) -> QRect:
        # Keep a piano-ish shape: about 3.2 times as wide as tall, centered.
        w = min(self.width(), int(self.height() * 3.2))
        h = min(self.height(), int(w / 3.2))
        return QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h)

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
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(10, self.key_rect("a").width() // 4))
        p.setFont(font)
        for letter in WHITE:
            r = QRectF(self.key_rect(letter)).adjusted(2, 0, -2, 0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["butter"] if letter == self.lit else "#f7f3ff"))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QColor(COLORS["ink"]))
            p.drawText(r.adjusted(0, 0, 0, -12), Qt.AlignHCenter | Qt.AlignBottom, letter.upper())
        for letter in BLACK_AFTER.values():
            r = QRectF(self.key_rect(letter))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["butter"] if letter == self.lit else COLORS["ink"]))
            p.drawRoundedRect(r, 8, 8)
            p.setPen(QColor(COLORS["ink"] if letter == self.lit else COLORS["lavender"]))
            p.drawText(r.adjusted(0, 0, 0, -8), Qt.AlignHCenter | Qt.AlignBottom, letter.upper())
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        letter = self.letter_at(event.position().toPoint())
        if letter:
            self.game.play(letter)


class PianoWidget(GameWidget):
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

    def build(self, body: QVBoxLayout) -> None:
        self.boot = QLabel(objectName="piano-boot")
        self.boot.setStyleSheet(f"color: {COLORS['mint']}; font-family: Menlo, Consolas, monospace;")
        body.addWidget(self.boot, 0, Qt.AlignHCenter)
        self.sheet = QLabel(mercy_text(), objectName="piano-sheet")
        self.sheet.setStyleSheet(f"color: {COLORS['lavender']}; font-family: Menlo, Consolas, "
                                 "monospace; font-size: 14px; padding-bottom: 10px;")
        self.sheet.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.sheet.hide()
        body.addWidget(self.sheet, 0, Qt.AlignHCenter)
        self.hint = QLabel(objectName="piano-hint", alignment=Qt.AlignCenter, wordWrap=True)
        self.hint.setStyleSheet(f"color: {COLORS['butter']}; font-size: 17px; font-weight: 700;")
        body.addWidget(self.hint)
        self.mercy = QPushButton("📜 Mercy sheet", objectName="piano-mercy")
        self.mercy.setProperty("kind", "ghost")
        self.mercy.setFocusPolicy(Qt.NoFocus)
        self.mercy.clicked.connect(self.toggle_mercy)
        body.addWidget(self.mercy, 0, Qt.AlignHCenter)
        self.keys = PianoKeys(self)
        body.addWidget(self.keys, 1)
        self.progress = QLabel(objectName="piano-progress", alignment=Qt.AlignCenter)
        self.progress.setStyleSheet(f"color: {COLORS['pink']}; font-size: 20px;")
        body.addWidget(self.progress)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.setFocus()

    def toggle_mercy(self) -> None:
        showing = not self.sheet.isVisible()
        self.sheet.setVisible(showing)
        self.boot.setVisible(not showing)
        self.mercy.setText("Hide mercy sheet" if showing else "📜 Mercy sheet")
        self.setFocus()

    def _boot_tick(self) -> None:
        self._boot_step += 1
        self.boot.setText("\n".join(BOOT_LINES[: self._boot_step]))
        if self._boot_step >= len(BOOT_LINES):
            self._finish_boot()
        else:
            QTimer.singleShot(int(self.boot_seconds * 1000 / len(BOOT_LINES)), self, self._boot_tick)

    def _finish_boot(self) -> None:
        self.booted = True
        self.boot.setText("\n".join(BOOT_LINES))
        self.hint.setText(f"Hint: {self.model.melody.hint}")
        self._status("")

    def _status(self, message: str) -> None:
        total = len(self.model.melody.notes)
        dots = "●" * self.model.progress + "○" * (total - self.model.progress)
        self.progress.setText(f"{dots}\n{message}" if message else dots)

    def play(self, letter: str) -> None:
        if not self.booted or self.is_finished or letter not in KEYMAP:
            return
        note = KEYMAP[letter]
        audio.play_tone(note_freq(note))
        self.keys.lit = letter
        self.keys.update()
        QTimer.singleShot(LIGHT_MS, self, self._unlight)
        result = self.model.press(note)
        if result == "done":
            self.win()
        elif result == "wrong":
            self._status("✗ Wrong. From the top.")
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
