"""NC101's own line icons, drawn in code on a 24x24 grid so they're sharp at any size."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

STROKE = 1.75


def _line(path: QPainterPath, *points: tuple[float, float]) -> None:
    path.moveTo(*points[0])
    for x, y in points[1:]:
        path.lineTo(x, y)


def _lock(path: QPainterPath, is_open: bool) -> None:
    path.addRoundedRect(QRectF(4, 10, 16, 11), 1.5, 1.5)
    path.moveTo(8, 10)
    path.lineTo(8, 7)
    path.arcTo(QRectF(8, 3, 8, 8), 180, -145 if is_open else -180)
    if not is_open:
        path.lineTo(16, 10)
    _line(path, (12, 14), (12, 17))


def _speaker(path: QPainterPath) -> None:
    _line(path, (3, 9), (7, 9), (12.5, 4.5), (12.5, 19.5), (7, 15), (3, 15), (3, 9))


def icon_path_for(name: str) -> QPainterPath:
    p = QPainterPath()
    if name in ("lock", "unlock"):
        _lock(p, name == "unlock")
    elif name == "power":
        _line(p, (12, 3), (12, 11))
        p.arcMoveTo(QRectF(4, 5, 16, 16), 55)
        p.arcTo(QRectF(4, 5, 16, 16), 55, -290)
    elif name == "back":
        _line(p, (20, 12), (4, 12))
        _line(p, (10.5, 5.5), (4, 12), (10.5, 18.5))
    elif name == "file":
        _line(p, (14, 3), (5.5, 3), (5.5, 21), (18.5, 21), (18.5, 7.5), (14, 3), (14, 7.5),
              (18.5, 7.5))
        _line(p, (12, 11), (12, 17))
        _line(p, (9.5, 14.7), (12, 17.2), (14.5, 14.7))
    elif name == "speaker":
        _speaker(p)
        p.arcMoveTo(QRectF(11.5, 8, 8, 8), 50)
        p.arcTo(QRectF(11.5, 8, 8, 8), 50, -100)
        p.arcMoveTo(QRectF(9, 4.5, 14, 15), 48)
        p.arcTo(QRectF(9, 4.5, 14, 15), 48, -96)
    elif name == "speaker-off":
        _speaker(p)
        _line(p, (16, 9.5), (21, 14.5))
        _line(p, (21, 9.5), (16, 14.5))
    elif name == "notes":
        _line(p, (8.5, 17.5), (8.5, 5.5), (20, 3), (20, 15))
        p.addEllipse(QPointF(5.8, 17.5), 2.7, 2.7)
        p.addEllipse(QPointF(17.3, 15), 2.7, 2.7)
    elif name == "eraser":
        _line(p, (9, 20), (3.5, 14.5), (14, 4), (20.5, 10.5), (11, 20), (9, 20))
        _line(p, (8.7, 9.3), (15.2, 15.8))
        _line(p, (11, 20), (20.5, 20))
    elif name == "key":
        p.addEllipse(QPointF(8, 15.5), 4.5, 4.5)
        _line(p, (11.3, 12.3), (20, 3.6))
        _line(p, (16, 7.6), (19, 10.6))
    else:
        raise KeyError(name)
    return p


def draw_icon(p: QPainter, name: str, rect: QRectF, color: QColor | str) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(rect.topLeft())
    p.scale(rect.width() / 24, rect.height() / 24)
    p.setPen(QPen(QColor(color), STROKE, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(icon_path_for(name))
    p.restore()
