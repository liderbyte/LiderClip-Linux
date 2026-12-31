"""Lucide-style vector icons drawn with QPainter.

All icons use a 24x24 grid with round caps and joins, so the UI needs no
external icon files and stays crisp on HiDPI screens.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_STROKE = 1.8


def _arc(path: QPainterPath, cx: float, cy: float, r: float, a0: float, a1: float) -> None:
    path.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), a0, a1 - a0)


def _polyline(painter: QPainter, *points: tuple[float, float]) -> None:
    path = QPainterPath()
    path.moveTo(points[0][0], points[0][1])
    for x, y in points[1:]:
        path.lineTo(x, y)
    painter.drawPath(path)


# --------------------------------------------------------------------- icons
def _copy(p: QPainter) -> None:
    back = QPainterPath()
    back.moveTo(5, 15)
    back.lineTo(4, 15)
    _arc(back, 4, 13, 2, -90, -180)
    back.lineTo(2, 4)
    _arc(back, 4, 4, 2, 180, 90)
    back.lineTo(13, 2)
    _arc(back, 13, 4, 2, 90, 0)
    back.lineTo(15, 5)
    p.drawPath(back)
    p.drawRoundedRect(QRectF(9, 9, 11, 11), 2, 2)


def _check(p: QPainter) -> None:
    _polyline(p, (20, 6.5), (9.2, 17.3), (4, 12.1))


def _search(p: QPainter) -> None:
    p.drawEllipse(QPointF(11, 11), 7, 7)
    _polyline(p, (16.2, 16.2), (21, 21))


def _pin(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(8.5, 3.5)
    path.lineTo(15.5, 3.5)
    path.lineTo(15.5, 10)
    path.lineTo(18.5, 14)
    path.lineTo(5.5, 14)
    path.lineTo(8.5, 10)
    path.closeSubpath()
    p.drawPath(path)
    _polyline(p, (12, 14), (12, 21))


def _gear(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 6.2, 6.2)
    p.drawEllipse(QPointF(12, 12), 2.5, 2.5)
    for i in range(8):
        angle = math.radians(i * 45)
        x1 = 12 + math.cos(angle) * 6.2
        y1 = 12 + math.sin(angle) * 6.2
        x2 = 12 + math.cos(angle) * 8.8
        y2 = 12 + math.sin(angle) * 8.8
        _polyline(p, (x1, y1), (x2, y2))


def _grid(p: QPainter) -> None:
    for x, y in ((3.5, 3.5), (13.5, 3.5), (3.5, 13.5), (13.5, 13.5)):
        p.drawRoundedRect(QRectF(x, y, 7, 7), 1.8, 1.8)


def _chevron_down(p: QPainter) -> None:
    _polyline(p, (6, 9), (12, 15), (18, 9))


def _link(p: QPainter) -> None:
    p.save()
    p.translate(12, 12)
    p.rotate(-45)
    p.drawRoundedRect(QRectF(-10.5, -3.4, 10.5, 6.8), 3.4, 3.4)
    p.drawRoundedRect(QRectF(0, -3.4, 10.5, 6.8), 3.4, 3.4)
    p.restore()


def _file_text(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(13.5, 2.5)
    path.lineTo(6.5, 2.5)
    _arc(path, 6.5, 5, 2.5, 90, 180)
    path.lineTo(4, 19)
    _arc(path, 6.5, 19, 2.5, 180, 270)
    path.lineTo(17.5, 21.5)
    _arc(path, 17.5, 19, 2.5, 270, 360)
    path.lineTo(20, 8.5)
    path.closeSubpath()
    p.drawPath(path)
    _polyline(p, (13.5, 2.5), (13.5, 8.5), (20, 8.5))
    _polyline(p, (8.5, 12), (15.5, 12))
    _polyline(p, (8.5, 15.5), (15.5, 15.5))
    _polyline(p, (8.5, 19), (13, 19))


def _mail(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3, 5, 18, 14), 2.6, 2.6)
    _polyline(p, (3.5, 7.5), (12, 13.5), (20.5, 7.5))


def _phone(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(6.4, 3.2)
    path.lineTo(9.4, 3.2)
    path.lineTo(10.9, 7.4)
    path.lineTo(8.7, 9.0)
    path.cubicTo(9.8, 11.6, 12.4, 14.2, 15.0, 15.3)
    path.lineTo(16.6, 13.1)
    path.lineTo(20.8, 14.6)
    path.lineTo(20.8, 17.6)
    path.cubicTo(20.8, 19.3, 19.5, 20.7, 17.8, 20.7)
    path.cubicTo(9.8, 20.7, 3.3, 14.2, 3.3, 6.2)
    path.cubicTo(3.3, 4.5, 4.7, 3.2, 6.4, 3.2)
    path.closeSubpath()
    p.drawPath(path)


def _droplet(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12, 3)
    path.cubicTo(12, 3, 5.5, 10.5, 5.5, 14.5)
    path.cubicTo(5.5, 18.1, 8.4, 21, 12, 21)
    path.cubicTo(15.6, 21, 18.5, 18.1, 18.5, 14.5)
    path.cubicTo(18.5, 10.5, 12, 3, 12, 3)
    path.closeSubpath()
    p.drawPath(path)


def _image(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3, 4, 18, 16), 2.6, 2.6)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(8.3, 9.3), 1.4, 1.4)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _polyline(p, (4.5, 17.5), (9.5, 12.5), (13, 16), (15.8, 13.2), (19.5, 17.5))


def _code(p: QPainter) -> None:
    _polyline(p, (16, 6), (21.5, 12), (16, 18))
    _polyline(p, (8, 6), (2.5, 12), (8, 18))
    _polyline(p, (13.6, 4.5), (10.4, 19.5))


def _folder(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3, 5, 18, 14.5), 2.4, 2.4)
    _polyline(p, (3, 9), (21, 9))


def _clipboard(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(6, 4.5, 12, 16.5), 2.2, 2.2)
    p.drawRoundedRect(QRectF(9, 2.5, 6, 3.6), 1.3, 1.3)
    _polyline(p, (9.5, 11), (14.5, 11))
    _polyline(p, (9.5, 14.5), (14.5, 14.5))


def _paste(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(6, 4.5, 12, 16.5), 2.2, 2.2)
    p.drawRoundedRect(QRectF(9, 2.5, 6, 3.6), 1.3, 1.3)
    _polyline(p, (12, 10), (12, 16.5))
    _polyline(p, (9.3, 13.8), (12, 16.5), (14.7, 13.8))


def _x(p: QPainter) -> None:
    _polyline(p, (6, 6), (18, 18))
    _polyline(p, (18, 6), (6, 18))


def _trash(p: QPainter) -> None:
    _polyline(p, (3.5, 6), (20.5, 6))
    body = QPainterPath()
    body.moveTo(18.5, 6)
    body.lineTo(18.5, 19)
    _arc(body, 16.5, 19, 2, 0, -90)
    body.lineTo(7.5, 21)
    _arc(body, 7.5, 19, 2, -90, -180)
    body.lineTo(5.5, 6)
    p.drawPath(body)
    lid = QPainterPath()
    lid.moveTo(8.5, 6)
    lid.lineTo(8.5, 4)
    _arc(lid, 10, 4, 1.5, 180, 90)
    lid.lineTo(14, 2.5)
    _arc(lid, 14, 4, 1.5, 90, 0)
    lid.lineTo(15.5, 6)
    p.drawPath(lid)
    _polyline(p, (10, 10.5), (10, 16.5))
    _polyline(p, (14, 10.5), (14, 16.5))


def _shield(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12, 2.6)
    path.lineTo(19.5, 5.4)
    path.lineTo(19.5, 11.5)
    path.cubicTo(19.5, 16.3, 16.4, 19.4, 12, 21.4)
    path.cubicTo(7.6, 19.4, 4.5, 16.3, 4.5, 11.5)
    path.lineTo(4.5, 5.4)
    path.closeSubpath()
    p.drawPath(path)
    _polyline(p, (8.8, 11.8), (11, 14), (15.2, 9.8))


def _keyboard(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(2, 6, 20, 12), 2.4, 2.4)
    p.setBrush(p.pen().color())
    for x in (6, 9.5, 13, 16.5):
        p.drawEllipse(QPointF(x, 10), 0.55, 0.55)
    for x in (9.5, 14.5):
        p.drawEllipse(QPointF(x, 13.8), 0.55, 0.55)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _polyline(p, (6.2, 13.8), (6.4, 13.8))


def _sliders(p: QPainter) -> None:
    for y in (6, 12, 18):
        _polyline(p, (3.5, y), (20.5, y))
    for x, y in ((8, 6), (16, 12), (10, 18)):
        p.drawEllipse(QPointF(x, y), 2.3, 2.3)


def _info(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _polyline(p, (12, 11), (12, 16.5))
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 7.8), 0.9, 0.9)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _clock(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _polyline(p, (12, 7), (12, 12), (15.5, 14))


def _power(p: QPainter) -> None:
    path = QPainterPath()
    path.arcMoveTo(QRectF(3.5, 5.5, 17, 17), 55)
    path.arcTo(QRectF(3.5, 5.5, 17, 17), 55, -290)
    p.drawPath(path)
    _polyline(p, (12, 3), (12, 12))


def _minimize(p: QPainter) -> None:
    _polyline(p, (5, 12), (19, 12))


def _chevron_right(p: QPainter) -> None:
    _polyline(p, (9, 6), (15, 12), (9, 18))


def _sparkles(p: QPainter) -> None:
    _polyline(p, (12, 3), (13.8, 9.2), (20, 11), (13.8, 12.8), (12, 19), (10.2, 12.8), (4, 11), (10.2, 9.2), (12, 3))
    _polyline(p, (19, 3.5), (19, 6.5))
    _polyline(p, (17.5, 5), (20.5, 5))


_DRAWERS = {
    "copy": _copy,
    "check": _check,
    "search": _search,
    "pin": _pin,
    "gear": _gear,
    "grid": _grid,
    "chevron-down": _chevron_down,
    "chevron-right": _chevron_right,
    "link": _link,
    "file-text": _file_text,
    "image": _image,
    "droplet": _droplet,
    "mail": _mail,
    "phone": _phone,
    "code": _code,
    "folder": _folder,
    "clipboard": _clipboard,
    "paste": _paste,
    "x": _x,
    "trash": _trash,
    "shield": _shield,
    "keyboard": _keyboard,
    "sliders": _sliders,
    "info": _info,
    "clock": _clock,
    "power": _power,
    "minimize": _minimize,
    "sparkles": _sparkles,
}

KIND_ICONS = {
    "text": "file-text",
    "link": "link",
    "image": "image",
    "code": "code",
    "color": "droplet",
    "number": "phone",
    "mail": "mail",
    "path": "folder",
}


def icon_pixmap(name: str, size: int, color: str | QColor, dpr: float = 1.0) -> QPixmap:
    """Render one icon to a pixmap of logical ``size`` pixels."""
    phys = max(1, int(round(size * dpr)))
    pixmap = QPixmap(phys, phys)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    drawer = _DRAWERS.get(name, _clipboard)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    # Coordinates are logical pixels on a HiDPI pixmap: scale the 24px grid to size.
    painter.scale(size / 24.0, size / 24.0)
    pen = QPen(QColor(color), _STROKE, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    drawer(painter)
    painter.end()
    return pixmap


def icon(name: str, size: int, color: str | QColor) -> QIcon:
    result = QIcon()
    result.addPixmap(icon_pixmap(name, size, color, 1.0))
    result.addPixmap(icon_pixmap(name, size, color, 2.0))
    return result


def check_badge(size: int, circle_color: str, check_color: str = "#FFFFFF") -> QPixmap:
    """Blue circle with a white check mark (history counter badge)."""
    dpr = 2.0
    phys = int(size * dpr)
    pixmap = QPixmap(phys, phys)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(circle_color))
    painter.drawEllipse(QRectF(0, 0, size, size))
    painter.translate(size / 2.0, size / 2.0)
    painter.scale(size * 0.62 / 24.0, size * 0.62 / 24.0)
    painter.translate(-12, -12)
    pen = QPen(QColor(check_color), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    _check(painter)
    painter.end()
    return pixmap
