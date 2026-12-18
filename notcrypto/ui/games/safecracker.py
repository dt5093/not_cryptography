"""Safe Cracker in a window: a big dial you drag (or nudge with the arrow keys). It clicks and
wobbles on the number you're after; reverse right there to lock it in."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QEasingCurve, QPointF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from notcrypto import audio
from notcrypto.games.safecracker import DIAL, SafeModel
from notcrypto.ui.games.base import GameWidget
from notcrypto.ui.theme import COLORS, display_font
from notcrypto.ui.vault import Segments, draw_dial

NOTCH_DEGREES = 360 / DIAL
POINTER = 30             # the butter triangle above the dial, in pixels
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
        c = QPointF(self.rect().center())
        size = min(self.width(), self.height() - 2 * POINTER) - 8
        r = size / 2 * (512 / 520)
        p.setPen(Qt.NoPen)
        for grow, alpha in ((14, 26), (8, 34), (3, 46)):      # a soft edge where it lifts off
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawEllipse(c + QPointF(0, grow), r + grow / 2, r + grow / 2)
        p.setBrush(QColor(COLORS["raised"]))
        p.drawEllipse(c, r, r)
        # Numbers run counter-clockwise like a real safe, so turning clockwise (right) brings
        # the next number up under the pointer, which always reads `position`.
        turn = self.game.model.position * NOTCH_DEGREES + self._wobble_offset()
        draw_dial(p, c, size, 0.92, turn)
        hub = r * 0.29
        p.setPen(QPen(QColor(237, 241, 236, 56), 1))
        p.setBrush(QColor(COLORS["lifted"]))
        p.drawEllipse(c, hub, hub)
        # A grip line on the hub, so you can see it turn.
        p.save()
        p.translate(c)
        p.rotate(turn)
        p.setPen(QPen(QColor(237, 241, 236, 120), max(2.0, r * 0.012), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(0, -hub * 0.82), QPointF(0, -hub * 0.5))
        p.restore()
        # Fixed pointer at the top.
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["butter"]))
        tip = QPointF(c.x(), c.y() - r + 3)
        half = POINTER * 0.48
        p.drawPolygon([tip, tip + QPointF(-half, -POINTER), tip + QPointF(half, -POINTER)])
        p.end()


class SafeCrackerWidget(GameWidget):
    TITLE = "Safe Cracker"
    INSTRUCTIONS = ("Find three numbers: right, left, right. Drag the dial, or use ← → for one "
                    "notch. Soft beeps mean you're close; a click and a wobble mean you're on "
                    "it: reverse to lock it in. Go one past and you start over.")
    PANEL_WIDTH = 360
    DIAL = None          # this game has a real one
    TIME_LIMIT = 90
    MUSIC_LEVEL = 0.15  # quiet, so you can hear the click

    def __init__(self, progress_label: str = "", rng: random.Random | None = None,
                 parent: QWidget | None = None) -> None:
        self.model = SafeModel(rng=rng)
        self.last_result = ""
        super().__init__(progress_label, parent)
        self.setFocusPolicy(Qt.StrongFocus)

    def build(self, panel: QVBoxLayout, stage: QVBoxLayout) -> None:
        panel.addStretch(1)
        self.message = self.label("", "safe-message", px=15, color="secondary")
        panel.addWidget(self.message)
        panel.addSpacing(14)
        self.status = self.label("", "safe-status", px=24, maker=display_font, weight=700)
        panel.addWidget(self.status)
        panel.addSpacing(18)
        self.segments = Segments(3, 0)
        panel.addWidget(self.segments)
        panel.addSpacing(30)
        self.dial = SafeDial(self)
        stage.addWidget(self.dial, 1)
        self.refresh()

    def refresh(self) -> None:
        m = self.model
        self.segments.show_progress(3 if m.opened else m.step)
        if m.opened:
            self.status.setText("Open!")
        else:
            way = "right" if m.direction > 0 else "left"
            self.status.setText(f"Number {m.step + 1} of 3: turn {way}")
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
