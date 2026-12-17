"""Safe Cracker in a window: a big dial you drag (or nudge with the arrow keys). It clicks and
wobbles on the number you're after; reverse right there to lock it in."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.safecracker import DIAL, SafeModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS

NOTCH_DEGREES = 360 / DIAL
WOBBLE_MS = 180
WOBBLE_DEGREES = 4.0
CLICK_HZ = 1800
APPROACH_HZ = 1100      # a softer, lower tick in the last few notches before the number
APPROACH_NOTCHES = 5
APPROACH_VOLUME = (0.08, 0.3)  # farthest → nearest; the click itself is 1.0
SLIP_TEXT = "Slipped past it. Back to the first number, same combination."


class SafeDial(QWidget):
    def __init__(self, game: "SafeCrackerWidget") -> None:
        super().__init__()
        self.game = game
        self.setMinimumSize(260, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.NoFocus)
        self._drag_angle: float | None = None
        self._carry = 0.0
        self._wobble = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=WOBBLE_MS)
        self._wobble.setEasingCurve(QEasingCurve.Linear)
        self._wobble.valueChanged.connect(lambda _v: self.update())

    @property
    def wobbling(self) -> bool:
        return self._wobble.state() == QVariantAnimation.Running

    def wobble(self) -> None:
        self._wobble.stop()
        self._wobble.start()

    def _wobble_offset(self) -> float:
        if not self.wobbling:
            return 0.0
        t = float(self._wobble.currentValue())
        return math.sin(t * math.pi * 4) * WOBBLE_DEGREES * (1 - t)

    # Drag: clockwise is RIGHT (+1), one notch per NOTCH_DEGREES ---------------
    def _angle(self, pos: QPointF) -> float:
        c = QPointF(self.rect().center())
        return math.degrees(math.atan2(pos.x() - c.x(), c.y() - pos.y()))  # clockwise from top

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_angle = self._angle(event.position())
            self._carry = 0.0

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_angle is None or not event.buttons() & Qt.LeftButton:
            return
        angle = self._angle(event.position())
        delta = (angle - self._drag_angle + 180) % 360 - 180
        self._drag_angle = angle
        self._carry += delta
        # Every notch the mouse crossed counts, even when one move jumps several.
        while abs(self._carry) >= NOTCH_DEGREES:
            step = 1 if self._carry > 0 else -1
            self._carry -= step * NOTCH_DEGREES
            if self.game.turn(step) in ("slip", "open"):
                self._carry = 0.0
                break

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_angle = None

    # Drawing ------------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 16
        c = QPointF(self.rect().center())
        r = side / 2
        # Door plate and dial body.
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["panel"]))
        p.drawEllipse(c, r, r)
        p.setBrush(QColor(COLORS["butter"]))
        p.drawEllipse(c, r * 0.86, r * 0.86)
        p.setBrush(QColor("#e8b94a"))
        p.drawEllipse(c, r * 0.30, r * 0.30)
        # Numbers run counter-clockwise like a real safe, so turning clockwise (RIGHT) brings
        # the next number up under the pointer, which always reads `position`.
        rotation = self.game.model.position * NOTCH_DEGREES + self._wobble_offset()
        ink = QColor(COLORS["ink"])
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(10, int(r * 0.09)))
        p.setFont(font)
        for n in range(DIAL):
            a = math.radians(rotation - n * NOTCH_DEGREES)
            dx, dy = math.sin(a), -math.cos(a)
            long = n % 10 == 0
            inner = r * (0.70 if long else 0.76)
            p.setPen(QPen(ink, 2.5 if long else 1.2))
            p.drawLine(QPointF(c.x() + dx * inner, c.y() + dy * inner),
                       QPointF(c.x() + dx * r * 0.84, c.y() + dy * r * 0.84))
            if long:
                t = QPointF(c.x() + dx * r * 0.58, c.y() + dy * r * 0.58)
                p.drawText(QRectF(t.x() - 20, t.y() - 10, 40, 20), Qt.AlignCenter, str(n))
        # Fixed pointer at the top.
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["red"]))
        tip = QPointF(c.x(), c.y() - r * 0.84)
        p.drawPolygon([tip, QPointF(c.x() - r * 0.06, c.y() - r * 0.99),
                       QPointF(c.x() + r * 0.06, c.y() - r * 0.99)])
        p.end()


class SafeCrackerWidget(GameWidget):
    TITLE = "Safe Cracker"
    INSTRUCTIONS = ("Find three numbers: RIGHT, LEFT, RIGHT. Drag the dial, or use ← → for one "
                    "notch. Soft beeps mean you're close; a click and a wobble mean you're on it: reverse to lock it in. "
                    "Go one past and you start over. 90 seconds.")
    TIME_LIMIT = 90
    MUSIC_LEVEL = 0.15  # quiet, so you can hear the click

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        self.model = SafeModel(rng=rng)
        self.last_result = ""
        super().__init__(progress_label, parent)
        self.setFocusPolicy(Qt.StrongFocus)

    def build(self, body: QVBoxLayout) -> None:
        self.dial = SafeDial(self)
        body.addWidget(self.dial, 1)
        self.status = QLabel(objectName="safe-status", alignment=Qt.AlignCenter)
        self.status.setStyleSheet(f"color: {COLORS['butter']}; font-size: 20px; font-weight: 800;")
        body.addWidget(self.status)
        self.message = QLabel(objectName="safe-message", alignment=Qt.AlignCenter)
        self.message.setStyleSheet(f"color: {COLORS['pink']}; min-height: 22px;")
        body.addWidget(self.message)
        self.refresh()

    def refresh(self) -> None:
        m = self.model
        dots = " ".join("●" if i < m.step else "○" for i in range(3))
        if m.opened:
            self.status.setText(f"🔓 Open!   {dots}")
        else:
            way = "RIGHT ▸" if m.direction > 0 else "◂ LEFT"
            self.status.setText(f"Number {m.step + 1} of 3: turn {way}   {dots}")
        self.dial.update()

    def turn(self, delta: int) -> str:
        if self.is_finished:
            return "open"
        result = self.model.turn(delta)
        self.last_result = result
        if result in ("click", "locked", "open"):
            audio.play_tone(CLICK_HZ, 0.03)
            self.dial.wobble()
        elif result == "move" and 0 < (to_go := self.model.notches_to_go()) <= APPROACH_NOTCHES:
            quiet, loud = APPROACH_VOLUME
            closeness = (APPROACH_NOTCHES - to_go) / (APPROACH_NOTCHES - 1)
            audio.play_tone(APPROACH_HZ, 0.02, volume=quiet + (loud - quiet) * closeness)
        if result == "slip":
            self.message.setText(SLIP_TEXT)
        elif result == "locked":
            self.message.setText(f"Locked in. Number {self.model.step + 1}: turn the other way.")
        self.refresh()
        if result == "open":
            self.win()
        return result

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        plain = not event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier)
        if plain and event.key() == Qt.Key_Right:
            self.turn(+1)
        elif plain and event.key() == Qt.Key_Left:
            self.turn(-1)
        else:
            super().keyPressEvent(event)
