"""Reusable UI widgets: clipboard cards, icon buttons, toggle switches."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.detector import parse_hex_color
from core.models import KIND_COLOR, KIND_IMAGE, ClipboardItem
from ui import icons, theme

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

_THUMB_CACHE: dict[tuple[str, int, int, int], QPixmap] = {}


def asset_pixmap(name: str, width: int, height: int | None = None) -> QPixmap:
    """Load an asset as a HiDPI pixmap scaled to logical width/height."""
    path = ASSETS_DIR / name
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return pixmap
    height = height or width
    dpr = 2.0
    scaled = pixmap.scaled(
        int(width * dpr),
        int(height * dpr),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.setDevicePixelRatio(dpr)
    return scaled


def rounded_image(path: str, width: int, height: int, radius: int = 8) -> QPixmap | None:
    """Center-cropped rounded thumbnail of an image file (cached)."""
    key = (path, width, height, radius)
    cached = _THUMB_CACHE.get(key)
    if cached is not None:
        return cached
    source = QPixmap(path)
    if source.isNull():
        return None
    dpr = 2.0
    pw, ph = int(width * dpr), int(height * dpr)
    scaled = source.scaled(
        pw, ph, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
    )
    x = max(0, (scaled.width() - pw) // 2)
    y = max(0, (scaled.height() - ph) // 2)
    cropped = scaled.copy(x, y, pw, ph)
    out = QPixmap(pw, ph)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, pw, ph), radius * dpr, radius * dpr)
    painter.setClipPath(clip)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    out.setDevicePixelRatio(dpr)
    if len(_THUMB_CACHE) > 96:
        _THUMB_CACHE.clear()
    _THUMB_CACHE[key] = out
    return out


def color_swatch(value: str, size: int = 24) -> QPixmap:
    """Rounded swatch of a hex color; falls back to the color icon."""
    rgb = parse_hex_color(value)
    if rgb is None:
        return icons.icon_pixmap("droplet", size, theme.palette()["icon"], 2.0)
    dpr = 2.0
    phys = int(size * dpr)
    pixmap = QPixmap(phys, phys)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(theme.parse_color(theme.palette()["btnBorder"]), 1.2))
    painter.setBrush(QColor(*rgb))
    painter.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), 7, 7)
    painter.end()
    return pixmap


def relative_time(timestamp: float, now: float | None = None) -> str:
    now = time.time() if now is None else now
    delta = max(0.0, now - timestamp)
    if delta < 45:
        return "just now"
    if delta < 3600:
        return f"{int(delta // 60)} min ago"
    if delta < 86400:
        hours = int(delta // 3600)
        return "1 hour ago" if hours == 1 else f"{hours} hours ago"
    if delta < 7 * 86400:
        days = int(delta // 86400)
        return "yesterday" if days == 1 else f"{days} days ago"
    return time.strftime("%b %d", time.localtime(timestamp))


class ElidedLabel(QLabel):
    """A QLabel that elides its text with an ellipsis to fit the width."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self.setFullText(text)

    def setFullText(self, text: str) -> None:
        self._full = text
        self._elide()

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        metrics = QFontMetrics(self.font())
        width = max(10, self.width())
        self.setText(metrics.elidedText(self._full, Qt.TextElideMode.ElideRight, width))


class IconButton(QPushButton):
    """Round/square icon button with Lucide icon rendering."""

    def __init__(
        self,
        icon_name: str,
        icon_size: int,
        color: str,
        size: int,
        object_name: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._color = color
        self.setFixedSize(size, size)
        self.setObjectName(object_name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(icon_size, icon_size))
        self.set_icon(icon_name, color)

    def set_icon(self, name: str, color: str | None = None) -> None:
        self._icon_name = name
        if color is not None:
            self._color = color
        self.setIcon(icons.icon(name, self._icon_size, self._color))


class ToggleSwitch(QAbstractButton):
    """Animated iOS-style switch."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._pos = 1.0 if checked else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.toggled.connect(self._animate)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def _on_anim(self, value) -> None:  # type: ignore[no-untyped-def]
        self._pos = float(value)
        self.update()

    def setCheckedSilent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim.stop()
        self._pos = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = theme.palette()
        off = theme.parse_color(pal["switchTrack"])
        on = theme.parse_color(pal["accent"])
        pos = self._pos
        track = QColor(
            int(off.red() + (on.red() - off.red()) * pos),
            int(off.green() + (on.green() - off.green()) * pos),
            int(off.blue() + (on.blue() - off.blue()) * pos),
            int(off.alpha() + (on.alpha() - off.alpha()) * pos),
        )
        rect = QRectF(0, 0, self.width(), self.height())
        radius = self.height() / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(rect, radius, radius)
        knob_r = radius - 3.5
        cx = radius + (self.width() - 2 * radius) * pos
        painter.setBrush(QColor(pal["switchKnob"]))
        painter.drawEllipse(QPointF(cx, self.height() / 2.0), knob_r, knob_r)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(theme.parse_color(pal["accent"]))
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        painter.end()


class ClipboardCard(QFrame):
    """One clipboard history card."""

    copy_requested = Signal(object)
    pin_requested = Signal(object)
    paste_requested = Signal(object)
    selected = Signal(object, object)

    def __init__(self, item: ClipboardItem, show_timestamps: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.item = item
        self._show_timestamps = show_timestamps
        self._copy_reset_timer: QTimer | None = None
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(92 if item.kind == KIND_IMAGE else 84)

        pal = theme.palette()
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(12)

        self._icon_box = QLabel(self)
        self._icon_box.setObjectName("iconBox")
        self._icon_box.setFixedSize(52, 52)
        self._icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_box.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        if item.kind == KIND_COLOR:
            self._icon_box.setPixmap(color_swatch(item.content, 24))
        else:
            self._icon_box.setPixmap(
                icons.icon_pixmap(icons.KIND_ICONS.get(item.kind, "file-text"), 24, pal["icon"], 2.0)
            )
        root.addWidget(self._icon_box, 0, Qt.AlignmentFlag.AlignVCenter)

        center = QVBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(3)
        center.addStretch(1)
        if item.kind == KIND_IMAGE:
            self._thumb: QLabel | None = QLabel(self)
            self._thumb.setObjectName("thumb")
            self._thumb.setFixedSize(104, 46)
            self._thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._thumb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            pix = rounded_image(item.image_path, 102, 44, 7) if item.image_path else None
            if pix is not None:
                self._thumb.setPixmap(pix)
            else:
                self._thumb.setText("Image unavailable")
                self._thumb.setFont(theme.font(11))
                self._thumb.setStyleSheet(f"color: {pal['muted']};")
            center.addWidget(self._thumb, 0, Qt.AlignmentFlag.AlignLeft)
            self._title: ElidedLabel | None = None
        else:
            self._thumb = None
            title = ElidedLabel(item.preview, self)
            title.setObjectName("cardTitle")
            title.setFont(theme.font(15, QFont.Weight.Medium))
            title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self._title = title
            center.addWidget(title)
        self._meta = QLabel(self)
        self._meta.setObjectName("cardMeta")
        self._meta.setFont(theme.font(12))
        self._meta.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        center.addWidget(self._meta)
        center.addStretch(1)
        root.addLayout(center, 1)

        self.paste_btn: IconButton | None = None
        if item.kind != KIND_IMAGE:
            self.paste_btn = IconButton("paste", 15, pal["muted"], 28, "pasteBtn", self)
            self.paste_btn.setToolTip("Paste into active application")
            self.paste_btn.clicked.connect(self._on_paste_clicked)
            self.paste_btn.setVisible(False)
            root.addWidget(self.paste_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.pin_btn = IconButton("pin", 15, pal["muted"], 28, "pinBtn", self)
        self.pin_btn.setToolTip("Pin item")
        self.pin_btn.clicked.connect(self._on_pin_clicked)
        self.pin_btn.setVisible(item.pinned)
        root.addWidget(self.pin_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.copy_btn = IconButton("copy", 18, pal["textSecondary"], 38, "copyBtn", self)
        self.copy_btn.setToolTip("Copy")
        self.copy_btn.clicked.connect(self._on_copy_clicked)
        root.addWidget(self.copy_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.refresh_meta()
        self.set_pinned_visual(item.pinned)
        self.set_selected(False)

    # ------------------------------------------------------------------ text
    def refresh_meta(self) -> None:
        if self._show_timestamps:
            self._meta.setText(f"{self.item.kind_label} · {relative_time(self.item.created_at)}")
        else:
            self._meta.setText(self.item.kind_label)

    # --------------------------------------------------------------- visuals
    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()

    def set_pinned_visual(self, pinned: bool) -> None:
        pal = theme.palette()
        self.pin_btn.setProperty("pinned", "true" if pinned else "false")
        self.pin_btn.set_icon("pin", pal["accent"] if pinned else pal["muted"])
        self.pin_btn.setToolTip("Unpin item" if pinned else "Pin item")
        style = self.pin_btn.style()
        style.unpolish(self.pin_btn)
        style.polish(self.pin_btn)
        if not pinned and not self.underMouse():
            self.pin_btn.setVisible(False)

    def flash_copied(self, ok: bool = True) -> None:
        pal = theme.palette()
        self.copy_btn.set_icon("check" if ok else "copy", pal["accent"] if ok else pal["danger"])
        if self._copy_reset_timer is not None:
            self._copy_reset_timer.stop()
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(1100)
        timer.timeout.connect(self._restore_copy_icon)
        timer.start()
        self._copy_reset_timer = timer

    def _restore_copy_icon(self) -> None:
        pal = theme.palette()
        self.copy_btn.set_icon("copy", pal["textSecondary"])

    # ---------------------------------------------------------------- events
    def enterEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.pin_btn.setVisible(True)
        if self.paste_btn is not None:
            self.paste_btn.setVisible(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.pin_btn.setVisible(bool(self.item.pinned))
        if self.paste_btn is not None:
            self.paste_btn.setVisible(False)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(self.item, self)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_copy_clicked()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _on_copy_clicked(self) -> None:
        self.copy_requested.emit(self.item)

    def _on_pin_clicked(self) -> None:
        self.pin_requested.emit(self.item)

    def _on_paste_clicked(self) -> None:
        self.paste_requested.emit(self.item)
