#!/usr/bin/env python3
"""Generate LiderClip image assets from the approved brand logo.

Usage: python3 tools/make_assets.py
Reads logo.png from the project root and writes:
  assets/logo.png            full brand logo (emblem + wordmark)
  assets/logo-icon.png       clipboard emblem, transparent background (512px)
  assets/icons/liderclip-N.png  application icon at several sizes
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def extract_emblem(source: QImage) -> QImage:
    """Cut the clipboard emblem (top part) out of the brand logo."""
    width, height = source.width(), source.height()
    limit_y = int(height * 0.58)  # the wordmark starts below 60% of the image
    min_x, min_y, max_x, max_y = width, height, 0, 0
    step = 2
    for y in range(0, limit_y, step):
        for x in range(0, width, step):
            color = source.pixelColor(x, y)
            if max(color.red(), color.green(), color.blue()) > 70:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    pad = 10
    x0 = max(0, min_x - pad)
    y0 = max(0, min_y - pad)
    x1 = min(width, max_x + pad)
    y1 = min(limit_y, max_y + pad)

    ew, eh = x1 - x0, y1 - y0
    emblem = QImage(ew, eh, QImage.Format.Format_ARGB32)
    emblem.fill(Qt.GlobalColor.transparent)
    for y in range(eh):
        for x in range(ew):
            color = source.pixelColor(x0 + x, y0 + y)
            peak = max(color.red(), color.green(), color.blue())
            if peak < 10:
                continue
            scale = 255.0 / peak
            emblem.setPixelColor(
                x,
                y,
                QColor(
                    min(255, int(color.red() * scale)),
                    min(255, int(color.green() * scale)),
                    min(255, int(color.blue() * scale)),
                    min(255, peak),
                ),
            )
    return emblem


def square_with_emblem(emblem: QImage, canvas: int, fill: float) -> QImage:
    out = QImage(canvas, canvas, QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.transparent)
    pixmap = QPixmap.fromImage(emblem)
    target = int(canvas * fill)
    scaled = pixmap.scaled(
        target, target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.drawPixmap((canvas - scaled.width()) // 2, (canvas - scaled.height()) // 2, scaled)
    painter.end()
    return out


def app_icon(emblem: QImage, canvas: int) -> QImage:
    """Rounded dark app tile with the emblem inside."""
    out = QImage(canvas, canvas, QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    margin = canvas * 0.04
    rect = QRectF(margin, margin, canvas - 2 * margin, canvas - 2 * margin)
    radius = canvas * 0.22
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    gradient = QLinearGradient(QPointF(0, 0), QPointF(canvas, canvas))
    gradient.setColorAt(0.0, QColor("#23232A"))
    gradient.setColorAt(1.0, QColor("#08080A"))
    painter.fillPath(path, gradient)
    painter.setPen(QPen(QColor(255, 255, 255, 26), max(1.0, canvas * 0.008)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    pixmap = QPixmap.fromImage(emblem)
    target = int(canvas * 0.66)
    scaled = pixmap.scaled(
        target, target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    painter.drawPixmap((canvas - scaled.width()) // 2, (canvas - scaled.height()) // 2, scaled)
    painter.end()
    return out


def make_arrows(icons_dir: Path) -> None:
    """Small chevrons for combo boxes and spin boxes (QSS arrow images)."""
    for name, up in (("arrow-down.png", False), ("arrow-up.png", True)):
        image = QImage(24, 24, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#A2A2AC"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if up:
            painter.drawPolyline([QPointF(5, 15), QPointF(12, 8), QPointF(19, 15)])
        else:
            painter.drawPolyline([QPointF(5, 9), QPointF(12, 16), QPointF(19, 9)])
        painter.end()
        image.save(str(icons_dir / name), "PNG")


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    source_path = ROOT / "logo.png"
    if not source_path.exists():
        print("logo.png not found in project root", file=sys.stderr)
        return 1
    source = QImage(str(source_path)).convertToFormat(QImage.Format.Format_ARGB32)
    if source.isNull():
        print("could not read logo.png", file=sys.stderr)
        return 1

    assets = ROOT / "assets"
    icons_dir = assets / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_path, assets / "logo.png")

    emblem = extract_emblem(source)
    square_with_emblem(emblem, 512, 0.9).save(str(assets / "logo-icon.png"), "PNG")
    master = app_icon(emblem, 512)
    for size in SIZES:
        scaled = master.scaled(
            size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        scaled.save(str(icons_dir / f"liderclip-{size}.png"), "PNG")
    make_arrows(icons_dir)
    print(f"emblem {emblem.width()}x{emblem.height()} -> assets written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
