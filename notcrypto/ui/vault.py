"""The vault door every screen is built on: an engraved combination dial, one panel of frosted
glass over it, flat buttons, and the fade between screens."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import (QEasingCurve, QEvent, QPointF, QRect, QRectF, QSize, Qt,
                            QVariantAnimation)
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QTextOption
from PySide6.QtWidgets import (QLabel, QPushButton, QSizePolicy, QStackedWidget, QTextEdit,
                               QVBoxLayout, QWidget)

from notcrypto import audio
from notcrypto.ui import motion
from notcrypto.ui.icons import draw_icon
from notcrypto.ui.theme import COLORS, HAIRLINE, display_font, mono_font, text_font

NOTCH = 3.6            # degrees between two numbers on the dial
NOTCHES_PER_SCREEN = 3  # how far the dial turns when the screen changes
GLASS = QColor(23, 32, 29, 158)
EDGE = 24              # blur a little past the panel, so its edges look right
SMALLEST_TEXT = 14     # text never shrinks below this in a small window
BLUR_STEP = 2          # the glass is blurred at half the size: quicker, looks the same


# The dial -------------------------------------------------------------------------

def draw_dial(p: QPainter, center: QPointF, size: float, opacity: float, turn: float = 0.0,
              color: QColor | None = None) -> None:
    """A 0-99 combination dial, engraved in fine lines. `turn` is degrees clockwise."""
    s = size / 1040
    color = QColor(color or COLORS["text"])
    color.setAlphaF(opacity)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(center)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(color, 1.5 * s))
    for r in (508, 372, 250):
        p.drawEllipse(QPointF(0, 0), r * s, r * s)
    font = display_font(38 * s, weight=700, width=112)
    for n in range(100):
        p.save()
        p.rotate(turn - n * NOTCH)
        length = 64 if n % 10 == 0 else 40 if n % 5 == 0 else 26
        p.setPen(QPen(color, (3 if n % 10 == 0 else 1.5) * s))
        p.drawLine(QPointF(0, -500 * s), QPointF(0, (-500 + length) * s))
        if n % 10 == 0:
            p.setFont(font)
            p.drawText(QRectF(-60 * s, -436 * s, 120 * s, 50 * s), Qt.AlignCenter, str(n))
        p.restore()
    p.restore()


def _frost(mask: QImage, radius: int) -> QImage:
    """Blur a grey picture of the dial (three box blurs, as good as a Gaussian) and color it:
    black becomes the door, white the engraving."""
    w, h = mask.width(), mask.height()
    a = np.frombuffer(mask.constBits(), np.uint8).reshape(h, mask.bytesPerLine())[:, :w]
    a = a.astype(np.float32)
    k = 2 * radius + 1
    for _ in range(3):
        for axis in (0, 1):
            a = np.pad(a, [(radius, radius) if n == axis else (0, 0) for n in (0, 1)], mode="edge")
            n = a.shape[axis] - k + 1
            a = sum(a[i:i + n] if axis == 0 else a[:, i:i + n] for i in range(k)) / k
    shades = np.clip(a + 0.5, 0, 255).astype(np.uint8)
    image = QImage(shades.tobytes(), w, h, w, QImage.Format_Indexed8).copy()
    door, line = QColor(COLORS["bg"]), QColor(COLORS["text"])
    image.setColorTable([QColor.fromRgbF(*(x + (y - x) * n / 255 for x, y in zip(
        door.getRgbF()[:3], line.getRgbF()[:3]))).rgb() for n in range(256)])
    return image.convertToFormat(QImage.Format_RGB32)


# Small parts ------------------------------------------------------------------------

class Button(QPushButton):
    """Flat and quiet: "primary" is solid pink, "outline" a hairline, "text" just words,
    and "float" words (or an icon) that stay readable on top of anything."""

    def __init__(self, text: str = "", name: str = "", kind: str = "primary",
                 icon: str | None = None, align: Qt.AlignmentFlag = Qt.AlignHCenter,
                 height: int = 52) -> None:
        super().__init__(text)
        self.setObjectName(name)
        self.kind, self.icon_name, self.align = kind, icon, align
        self.setFont(text_font(17, 600))
        self.setFixedHeight(height)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self._ring = self._chosen = False
        self.clicked.connect(lambda: audio.play_sound("press"))
        self._glow = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=150)
        self._glow.valueChanged.connect(lambda _v: self.update())

    def set_icon(self, name: str) -> None:
        self.icon_name = name
        self.update()

    def set_chosen(self, chosen: bool) -> None:
        """For a button that's also a choice (the eraser): ring it while it's picked."""
        self._chosen = chosen
        self.update()

    def _content_width(self) -> int:
        words = self.fontMetrics().horizontalAdvance(self.text())
        return words + ((21 + (12 if self.text() else 0)) if self.icon_name else 0)

    def sizeHint(self) -> QSize:
        return QSize(self._content_width() + 40, self.height())

    minimumSizeHint = sizeHint

    def _hover(self, on: bool) -> None:
        self._glow.setDirection(QVariantAnimation.Forward if on else QVariantAnimation.Backward)
        self._glow.setDuration(1 if motion.reduced() else 150)
        self._glow.start()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hover(True)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._hover(False)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._ring = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._ring = False

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hover = float(self._glow.currentValue() or 0.0) if self.isEnabled() else 0.0
        r = QRectF(self.rect())
        front = QColor(COLORS["text"])
        fill, edge = QColor(237, 241, 236, int(16 * hover)), None
        if self.kind == "primary":
            a, b = QColor(COLORS["pink"]), QColor(COLORS["pink_hover"])
            fill = QColor.fromRgbF(*(x + (y - x) * hover for x, y in
                                     zip(a.getRgbF()[:3], b.getRgbF()[:3])))
            front = QColor(COLORS["ink"])
            if not self.isEnabled():
                fill, front = QColor(COLORS["lifted"]), QColor(COLORS["secondary"])
        elif self.kind == "float":
            fill, edge = QColor(COLORS["lifted" if hover > .5 else "raised"]), QColor(COLORS["line"])
        elif self.kind == "outline":
            edge = QColor(COLORS["text"]) if self._chosen else QColor(237, 241, 236, 56)
        if not self.isEnabled() and self.kind != "primary":
            front = QColor(COLORS["secondary"])
        if self.isDown():
            fill = fill.darker(112) if self.kind == "primary" else QColor(237, 241, 236, 28)
        p.setPen(QPen(edge, 2 if self._chosen else 1) if edge else Qt.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1) if edge else r, 4, 4)
        if self._ring:
            ring = COLORS["text"] if self.kind == "primary" else COLORS["pink"]
            p.setPen(QPen(QColor(ring), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 3, 3)
        x = 20.0 if self.align == Qt.AlignLeft else (r.width() - self._content_width()) / 2
        if self.icon_name:
            draw_icon(p, self.icon_name, QRectF(x, r.center().y() - 10.5, 21, 21), front)
            x += 33
        p.setPen(front)
        p.setFont(self.font())
        p.drawText(QRectF(x, 0, r.width() - x + 2, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   self.text())
        p.end()


class Segments(QWidget):
    """A row of short bars, some filled: numbers found, notes played, games beaten."""

    def __init__(self, count: int = 0, filled: int = 0, color: str = "pink") -> None:
        super().__init__()
        self.count, self.filled, self.color = count, filled, color
        self.setFixedHeight(6)

    def show_progress(self, filled: int, count: int | None = None) -> None:
        self.filled = filled
        self.count = self.count if count is None else count
        self.update()

    def paintEvent(self, event) -> None:
        if not self.count:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        gap = 8 if self.width() / self.count > 20 else 4
        w = (self.width() - gap * (self.count - 1)) / self.count
        for i in range(self.count):
            p.setBrush(QColor(COLORS[self.color]) if i < self.filled else QColor(237, 241, 236, 46))
            p.drawRoundedRect(QRectF(i * (w + gap), 0, w, 6), 1, 1)
        p.end()


def short_name(name: str, limit: int = 30) -> str:
    """A long file name with its middle cut out, so it fits on one line."""
    if len(name) <= limit:
        return name
    tail = limit // 2
    return f"{name[:limit - tail - 1]}…{name[-tail:]}"


class Words(QLabel):
    """A label that is exactly as tall as its wrapped text: never cut off, never spread out."""

    def __init__(self, text: str = "", name: str = "", wrap: bool = True) -> None:
        super().__init__(text, objectName=name, wordWrap=wrap)
        self.setSizePolicy(QSizePolicy.Preferred if wrap else QSizePolicy.Minimum,
                           QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        if self.wordWrap() and self.testAttribute(Qt.WA_Resized):
            hint.setHeight(self.heightForWidth(self.width()))
        return hint

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(hint.width(), self.sizeHint().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.wordWrap() and event.size().width() != event.oldSize().width():
            self.updateGeometry()


class PathBox(QTextEdit):
    """A full file path you can select and copy. Wraps anywhere, as paths have no spaces."""

    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setFrameShape(QTextEdit.NoFrame)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setFont(mono_font(13))
        self.setWordWrapMode(QTextOption.WrapAnywhere)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(f"background: transparent; color: {COLORS['secondary']};")
        self.document().setDocumentMargin(0)
        self.hide()

    def show_path(self, path) -> None:
        self.setPlainText(str(path) if path else "")
        self.setVisible(bool(path))
        self._fit()

    def _fit(self) -> None:
        self.setFixedHeight(math.ceil(self.document().size().height()) + 2)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()


# A screen ----------------------------------------------------------------------------

_resting_notch = 0  # where the dial was left: every screen carries on from there


class VaultScreen(QWidget):
    """One screen: the dial behind, a frosted panel (`panel`, a column) on the left or along the
    top, and the open part of the door (`stage`, a column) beside or below it."""

    SIDE = "left"                    # "left", "top" or "" for no panel
    PANEL_WIDTH = 600                # at the normal 1100px window; it scales with the window
    PANEL_MARGINS = (56, 60, 56, 48)
    STAGE_MARGINS = (0, 0, 0, 0)
    DIAL = (None, None, 900, 0.34)   # x, y, size, opacity in a 1100x800 window. No x: behind
                                     # the middle of the stage. None: no dial at all.

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.scale = 1.0
        self.dial_turn = _resting_notch * NOTCH
        self._type: list[tuple[QWidget, object, float, dict]] = []
        self.panel_box, self.stage_box = QWidget(self), QWidget(self)
        self.panel, self.stage = QVBoxLayout(self.panel_box), QVBoxLayout(self.stage_box)
        for lay in (self.panel, self.stage):
            lay.setSpacing(0)
        self._slide = 0
        self._frosted: tuple | None = None
        self._settle = QVariantAnimation(self)
        self._settle.setEasingCurve(QEasingCurve.InOutCubic)
        self._settle.valueChanged.connect(self._turned)
        self._enter = QVariantAnimation(self, startValue=float(motion.SLIDE_PX), endValue=0.0,
                                        duration=motion.FADE_MS)
        self._enter.setEasingCurve(QEasingCurve.OutCubic)
        self._enter.valueChanged.connect(self._slid)

    # Text that grows and shrinks with the window -------------------------------------
    def set_type(self, widget: QWidget, maker, px: float, **kw) -> None:
        self._type.append((widget, maker, px, kw))
        widget.setFont(maker(self._px(px), **kw))

    def _px(self, px: float) -> float:
        return max(px * self.scale, min(px, SMALLEST_TEXT))

    def label(self, text: str = "", name: str = "", px: float = 17, color: str = "text",
              maker=text_font, wrap: bool = True, **kw) -> QLabel:
        lab = Words(text, name, wrap)
        lab.setStyleSheet(f"color: {COLORS[color]};")
        self.set_type(lab, maker, px, **kw)
        return lab

    def heading(self, text: str, name: str = "", px: float = 40, wrap: bool = True) -> QLabel:
        return self.label(text, name, px, maker=display_font, wrap=wrap)

    # Where things go -----------------------------------------------------------------
    def panel_rect(self) -> QRect:
        w, h = self.width(), self.height()
        if self.SIDE == "left":
            return QRect(0, 0, round(min(self.PANEL_WIDTH * self.scale, w)), h)
        if self.SIDE == "top":
            need = (self.panel.heightForWidth(w) if self.panel.hasHeightForWidth()
                    else self.panel.sizeHint().height())
            return QRect(0, 0, w, min(h, need))
        return QRect()

    def stage_rect(self) -> QRect:
        glass = self.panel_rect()
        if self.SIDE == "left":
            return QRect(glass.width(), 0, self.width() - glass.width(), self.height())
        if self.SIDE == "top":
            return QRect(0, glass.height(), self.width(), self.height() - glass.height())
        return self.rect()

    def dial_place(self) -> tuple[QPointF, float, float] | None:
        if self.DIAL is None:
            return None
        x, y, size, opacity = self.DIAL
        grow = max(self.width() / 1100, self.height() / 800)
        if x is None:
            return QRectF(self.stage_rect()).center(), size * grow, opacity
        return QPointF(x / 1100 * self.width(), y / 800 * self.height()), size * grow, opacity

    def place(self) -> None:
        scale = min(1.3, max(0.8, min(self.width() / 1100, self.height() / 800)))
        if scale != self.scale:
            self.scale = scale
            for widget, maker, px, kw in self._type:
                widget.setFont(maker(self._px(px), **kw))
        self.panel.setContentsMargins(*(round(m * scale) for m in self.PANEL_MARGINS))
        self.stage.setContentsMargins(*(round(m * scale) for m in self.STAGE_MARGINS))
        self.panel.invalidate()
        self.panel_box.setGeometry(self.panel_rect().translated(self._slide, 0))
        self.stage_box.setGeometry(self.stage_rect())
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.place()

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.LayoutRequest and self.SIDE == "top":
            self.place()             # the top panel is as tall as its words
        return super().event(event)

    # Moving ----------------------------------------------------------------------------
    @property
    def settling(self) -> bool:
        return self._settle.state() == QVariantAnimation.Running

    def _turned(self, value) -> None:
        self.dial_turn = float(value)
        self.update()

    def _slid(self, value) -> None:
        self._slide = round(float(value))
        self.panel_box.move(self._slide, 0)

    def showEvent(self, event) -> None:
        global _resting_notch
        super().showEvent(event)
        self.place()
        start = _resting_notch * NOTCH
        _resting_notch = (_resting_notch + NOTCHES_PER_SCREEN) % 100
        self._settle.stop()
        if motion.reduced():
            self.dial_turn = _resting_notch * NOTCH
            return
        self._settle.setStartValue(start)
        self._settle.setEndValue(start + NOTCHES_PER_SCREEN * NOTCH)
        self._settle.setDuration(motion.SETTLE_MS)
        self._settle.start()
        self._enter.start()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._settle.stop()
        self._enter.stop()
        self._slide = 0

    # Painting --------------------------------------------------------------------------
    def paint_door(self, p: QPainter, color: QColor | None = None) -> None:
        place = self.dial_place()
        if place is not None:
            draw_dial(p, *place, turn=self.dial_turn, color=color)

    def paint_stage(self, p: QPainter) -> None:
        """Subclasses can draw on the open part of the door."""

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(COLORS["bg"]))
        glass = self.panel_rect()
        if self.SIDE != "top":       # wide games keep the area under the panel clear
            self.paint_door(p)
        if not glass.isEmpty():
            self._paint_glass(p, glass)
        self.paint_stage(p)
        p.end()

    def _frosted_dial(self, glass: QRect) -> QImage:
        small = QImage((glass.width() + 2 * EDGE) // BLUR_STEP + 1,
                       (glass.height() + 2 * EDGE) // BLUR_STEP + 1, QImage.Format_Grayscale8)
        small.fill(0)
        q = QPainter(small)
        q.scale(1 / BLUR_STEP, 1 / BLUR_STEP)
        q.translate(EDGE, EDGE)
        self.paint_door(q, QColor("white"))
        q.end()
        return _frost(small, 1)

    def _paint_glass(self, p: QPainter, glass: QRect) -> None:
        p.save()
        p.setClipRect(glass)
        if self.DIAL is not None:
            key = (glass.width(), glass.height(), self.width(), self.height(), self.dial_turn)
            if self._frosted is None or self._frosted[0] != key:  # only redo it when it moves
                self._frosted = (key, self._frosted_dial(glass))
            p.drawImage(QRectF(-EDGE, -EDGE, *(n * BLUR_STEP for n in
                                               self._frosted[1].size().toTuple())),
                        self._frosted[1])
        p.fillRect(glass, GLASS)
        p.restore()
        p.setPen(QPen(QColor(*HAIRLINE), 1))
        if self.SIDE == "left":
            p.drawLine(QPointF(glass.width() - .5, 0), QPointF(glass.width() - .5, glass.height()))
        else:
            p.drawLine(QPointF(0, glass.height() - .5), QPointF(glass.width(), glass.height() - .5))


# From one screen to the next -------------------------------------------------------------

class _Fade(QWidget):
    """A picture of the old screen, fading out over the new one. Clicks go straight through."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.picture = None
        self.anim = QVariantAnimation(self, startValue=1.0, endValue=0.0,
                                      duration=motion.FADE_MS)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(lambda _v: self.update())
        self.anim.finished.connect(self.stop)
        self.hide()

    def start(self, picture) -> None:
        self.picture = picture
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.anim.stop()
        self.anim.start()

    def stop(self) -> None:
        self.anim.stop()
        self.hide()
        self.picture = None

    def paintEvent(self, event) -> None:
        if self.picture is None:
            return
        p = QPainter(self)
        p.setOpacity(float(self.anim.currentValue()))
        p.drawPixmap(0, 0, self.picture)
        p.end()


class FadeStack(QStackedWidget):
    """A stack of screens that cross-fades when you change_to() another one."""

    def __init__(self) -> None:
        super().__init__()
        self.fade = _Fade(self)

    @property
    def fading(self) -> bool:
        return not self.fade.isHidden()

    def change_to(self, widget: QWidget) -> None:
        if widget is self.currentWidget():
            return
        self.fade.stop()
        picture = None
        if self.isVisible() and not motion.reduced():
            picture = self.grab()
        self.setCurrentWidget(widget)
        if picture is not None:
            self.fade.start(picture)
        if self.isVisible():
            audio.play_sound("turn")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fade.stop()
