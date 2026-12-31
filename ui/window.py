"""LiderClip main window."""

from __future__ import annotations

import hashlib
import logging
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QCursor,
    QFont,
    QGuiApplication,
    QKeyEvent,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from core import detector
from core.clipboard import BaseBackend, ClipboardMonitor
from core.models import ALL_KINDS, KIND_IMAGE, KIND_LABELS, ClipboardItem
from database import Database
from services import paste as paste_service
from services.desktop import active_window_class, app_matches_excluded
from services.hotkeys import HotkeyManager
from settings.settings import APP_NAME, Settings, data_dir
from ui import icons, theme
from ui.widgets import ASSETS_DIR, ClipboardCard, IconButton, asset_pixmap

logger = logging.getLogger("liderclip")

PAGE_SIZE = 40
_PANEL_WIDTH = 460
_PANEL_HEIGHT = 920
_SHADOW_X = 40
_SHADOW_TOP = 18
_SHADOW_BOTTOM = 50
_FLOAT_HEIGHT = 50
_FLOAT_INSET = 22
_FLOAT_GAP = 12


class _Bridge(QObject):
    """Thread-safe bridge from background callbacks to the GUI thread."""

    hotkey = Signal(str)
    hotkey_failed = Signal(str)
    paste_finished = Signal(bool)


class CategoryButton(QPushButton):
    """Pill button: grid icon, 'Category: All' text and a chevron."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("categoryBtn")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Choose category")
        self.setFixedHeight(48)
        self.setFont(theme.font(14, QFont.Weight.DemiBold))
        self.setIconSize(QSize(18, 18))
        self._chevron = QLabel(self)
        self._chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._label = ""
        self._restyle()

    def _restyle(self) -> None:
        pal = theme.palette()
        self.setIcon(icons.icon("grid", 18, pal["icon"]))
        self._chevron.setPixmap(icons.icon_pixmap("chevron-down", 16, pal["textSecondary"], 2.0))
        self._chevron.adjustSize()
        self._place_chevron()

    def set_category(self, kind: str | None) -> None:
        label = KIND_LABELS.get(kind, "All") if kind else "All"
        self._label = f"Category: {label}"
        self.setText(self._label)
        metrics = self.fontMetrics()
        width = 16 + 18 + 10 + metrics.horizontalAdvance(self._label) + 10 + 16 + 14
        self.setFixedWidth(width)
        self._place_chevron()

    def _place_chevron(self) -> None:
        self._chevron.move(self.width() - self._chevron.width() - 16, (self.height() - self._chevron.height()) // 2)

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._place_chevron()


class MainWindow(QWidget):
    """Frameless, rounded clipboard manager window."""

    def __init__(
        self,
        db: Database,
        settings: Settings,
        backend: BaseBackend,
        monitor: ClipboardMonitor | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self.backend = backend
        self.monitor = monitor

        self._cards: dict[int, ClipboardCard] = {}
        self._items: list[ClipboardItem] = []
        self._offset = 0
        self._has_more = True
        self._loading = False
        self._selected_id: int | None = None
        self._selected_card: ClipboardCard | None = None
        self._category: str | None = None
        self._drag_offset: QPoint | None = None
        self._allow_close = False
        self._alive = True
        self._settings_dialog = None
        self._applied_theme = settings.theme
        self._active_shortcuts: dict[str, str] | None = None
        self._hotkey_failures: set[str] = set()
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self._hide_notice)
        self._tray: QSystemTrayIcon | None = None
        self._previous_window = ""
        self._paste_delay_ms = paste_service.PASTE_DELAY_MS
        self._last_paste_hidden = True

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(
            _PANEL_WIDTH + 2 * _SHADOW_X,
            520 + _SHADOW_TOP + _SHADOW_BOTTOM,
        )
        self._apply_window_size()
        self._set_window_icon()

        self._build_ui()
        self._build_shortcuts()

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(90)
        self._search_timer.timeout.connect(self._on_search_changed)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(60_000)
        self._refresh_timer.timeout.connect(self._refresh_timestamps)
        self._refresh_timer.start()

        # Hotkeys (thread -> GUI thread via queued signals)
        self._bridge = _Bridge(self)
        self._bridge.hotkey.connect(self._on_hotkey)
        self._bridge.hotkey_failed.connect(self._on_hotkey_failed)
        self._bridge.paste_finished.connect(self._on_paste_finished)
        self._hotkeys = HotkeyManager(self._bridge.hotkey.emit, self._bridge.hotkey_failed.emit)

        if self.monitor is not None:
            self.monitor.captured.connect(self._on_captured)

        self._refresh(reset=True)
        self._update_counter()
        self.apply_settings(initial=True)

    # ------------------------------------------------------------------ setup
    def _apply_window_size(self) -> None:
        height = _PANEL_HEIGHT
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry().height()
            height = max(520, min(height, available - _SHADOW_TOP - _SHADOW_BOTTOM - 8))
        self.setFixedSize(
            _PANEL_WIDTH + 2 * _SHADOW_X,
            height + _SHADOW_TOP + _SHADOW_BOTTOM,
        )

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._position_controls()

    def _position_controls(self) -> None:
        if not hasattr(self, "controls"):
            return
        geo = self.panel.geometry()
        self.controls.setGeometry(
            geo.x() + _FLOAT_INSET,
            geo.y() + geo.height() - _FLOAT_INSET - _FLOAT_HEIGHT,
            geo.width() - 2 * _FLOAT_INSET,
            _FLOAT_HEIGHT,
        )

    def _set_window_icon(self) -> None:
        path = ASSETS_DIR / "icons" / "liderclip-256.png"
        if not path.exists():
            path = ASSETS_DIR / "logo-icon.png"
        if path.exists():
            from PySide6.QtGui import QIcon

            self.setWindowIcon(QIcon(str(path)))

    def _build_ui(self) -> None:
        pal = theme.palette()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(_SHADOW_X, _SHADOW_TOP, _SHADOW_X, _SHADOW_BOTTOM)
        outer.setSpacing(0)

        self.panel = QFrame(self)
        self.panel.setObjectName("panel")
        self._shadow = QGraphicsDropShadowEffect(self.panel)
        self._shadow.setBlurRadius(56)
        self._shadow.setOffset(0, 14)
        self._shadow.setColor(theme.parse_color(pal["windowShadow"]))
        self.panel.setGraphicsEffect(self._shadow)
        outer.addWidget(self.panel)

        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(22, 22, 22, _FLOAT_INSET + _FLOAT_HEIGHT + _FLOAT_GAP)
        layout.setSpacing(14)

        # ------------------------------------------------------------- header
        header = QWidget(self.panel)
        head = QHBoxLayout(header)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)

        self.logo_label = QLabel(header)
        self.logo_label.setObjectName("logoImage")
        self.logo_label.setFixedSize(56, 56)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo = asset_pixmap("logo-icon.png", 56, 56)
        if logo.isNull():
            logo = icons.icon_pixmap("clipboard", 40, pal["accent"], 2.0)
        self.logo_label.setPixmap(logo)
        head.addWidget(self.logo_label, 0, Qt.AlignmentFlag.AlignVCenter)

        divider = QFrame(header)
        divider.setObjectName("divider")
        divider.setFixedSize(1, 38)
        head.addWidget(divider, 0, Qt.AlignmentFlag.AlignVCenter)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(1)
        title = QLabel(APP_NAME, header)
        title.setObjectName("title")
        title.setFont(theme.font(25, QFont.Weight.Bold))
        subtitle = QLabel("Clipboard Manager for Linux", header)
        subtitle.setObjectName("subtitle")
        subtitle.setFont(theme.font(12))
        titles.addWidget(title)
        titles.addWidget(subtitle)
        head.addLayout(titles)
        head.addStretch(1)

        self.counter_pill = QFrame(header)
        self.counter_pill.setObjectName("counterPill")
        self.counter_pill.setFixedHeight(46)
        pill = QHBoxLayout(self.counter_pill)
        pill.setContentsMargins(10, 0, 16, 0)
        pill.setSpacing(9)
        self.counter_badge = QLabel(self.counter_pill)
        self.counter_badge.setFixedSize(26, 26)
        self.counter_badge.setPixmap(icons.check_badge(26, pal["accent"]))
        pill.addWidget(self.counter_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        self.counter_text = QLabel(self.counter_pill)
        self.counter_text.setObjectName("counterText")
        self.counter_text.setTextFormat(Qt.TextFormat.RichText)
        self.counter_text.setFont(theme.font(12))
        self.counter_text.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self.counter_text.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        pill.addWidget(self.counter_text, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.counter_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(header)

        # ------------------------------------------------------------- search
        self.search_input = QLineEdit(self.panel)
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("Search clipboard…")
        self.search_input.setFont(theme.font(14))
        self.search_input.setFixedHeight(40)
        self.search_input.setClearButtonEnabled(False)
        self.search_input.installEventFilter(self)
        self.search_input.textChanged.connect(self._on_search_text_changed)

        self.search_icon = QLabel(self.search_input)
        self.search_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.search_icon.setPixmap(icons.icon_pixmap("search", 17, pal["muted"], 2.0))
        self.search_icon.adjustSize()

        self.clear_btn = IconButton("x", 12, pal["muted"], 26, "iconBtn", self.search_input)
        self.clear_btn.setToolTip("Clear search")
        self.clear_btn.clicked.connect(self.search_input.clear)
        self.clear_btn.hide()
        layout.addWidget(self.search_input)

        # --------------------------------------------------------------- list
        self.stack = QStackedWidget(self.panel)
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.list_scroll = QScrollArea(self.stack)
        self.list_scroll.setObjectName("listArea")
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.list_scroll.viewport().setAutoFillBackground(False)
        self.list_scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)

        self.list_content = QWidget()
        self.list_content.setObjectName("listContent")
        self.list_content.setAutoFillBackground(False)
        self.list_layout = QVBoxLayout(self.list_content)
        self.list_layout.setContentsMargins(0, 0, 8, 4)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch(1)
        self.list_scroll.setWidget(self.list_content)
        self.stack.addWidget(self.list_scroll)

        # Empty state page
        self.empty_widget = QWidget(self.stack)
        self.empty_widget.setObjectName("listContent")
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setContentsMargins(24, 24, 24, 24)
        empty_layout.setSpacing(8)
        empty_layout.addStretch(1)
        self.empty_icon = QLabel(self.empty_widget)
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_icon.setPixmap(icons.icon_pixmap("clipboard", 44, pal["muted"], 2.0))
        empty_layout.addWidget(self.empty_icon)
        self.empty_title = QLabel("Clipboard is empty", self.empty_widget)
        self.empty_title.setObjectName("emptyTitle")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_title.setFont(theme.font(16, QFont.Weight.DemiBold))
        empty_layout.addWidget(self.empty_title)
        self.empty_hint = QLabel(
            "Copy text, links, code or images and they will appear here.", self.empty_widget
        )
        self.empty_hint.setObjectName("emptyHint")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setFont(theme.font(13))
        empty_layout.addWidget(self.empty_hint)
        empty_layout.addStretch(1)
        self.stack.addWidget(self.empty_widget)
        layout.addWidget(self.stack, 1)

        # ------------------------------------------- floating bottom controls
        # These float inside the bottom of the rounded panel, inside the window.
        self.controls = QWidget(self)
        self.controls.setObjectName("floatControls")
        self.controls.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        foot = QHBoxLayout(self.controls)
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(12)
        self.category_btn = CategoryButton(self.controls)
        self.category_btn.set_category(None)
        self.category_btn.clicked.connect(self._show_category_menu)
        foot.addWidget(self.category_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        foot.addStretch(1)
        self.gear_btn = IconButton("gear", 22, pal["icon"], _FLOAT_HEIGHT, "gearBtn", self.controls)
        self.gear_btn.setToolTip("Settings")
        self.gear_btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.gear_btn.clicked.connect(self.open_settings)
        foot.addWidget(self.gear_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self._float_shadow = QGraphicsDropShadowEffect(self.controls)
        self._float_shadow.setBlurRadius(34)
        self._float_shadow.setOffset(0, 10)
        self._float_shadow.setColor(theme.parse_color(pal["shadow"]))
        self.controls.setGraphicsEffect(self._float_shadow)
        self.controls.raise_()
        self._position_controls()
        self.setTabOrder(self.search_input, self.category_btn)
        self.setTabOrder(self.category_btn, self.gear_btn)

        # Toast notice (hidden by default)
        self.notice = QLabel(self.panel)
        self.notice.setObjectName("notice")
        self.notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.notice.setWordWrap(True)
        self.notice.setFont(theme.font(12, QFont.Weight.Medium))
        self.notice.hide()

    def _build_shortcuts(self) -> None:
        self._search_shortcut = QShortcut(QKeySequence(), self)
        self._search_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._search_shortcut.activated.connect(self.focus_search)

    # ------------------------------------------------------------- shortcuts
    def _apply_local_shortcuts(self) -> None:
        sequence = self.settings.shortcut("search")
        key = QKeySequence.fromString(sequence, QKeySequence.SequenceFormat.PortableText)
        self._search_shortcut.setKey(key)

    def _event_matches(self, event: QKeyEvent, action: str) -> bool:
        sequence = self.settings.shortcut(action)
        if not sequence:
            return False
        key = QKeySequence.fromString(sequence, QKeySequence.SequenceFormat.PortableText)
        if key.isEmpty():
            return False
        combination = event.keyCombination()
        return any(key[i] == combination for i in range(key.count()))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if self._event_matches(event, "close"):
            self.hide_manager()
            event.accept()
            return
        if self._event_matches(event, "copy"):
            self._copy_selected()
            event.accept()
            return
        if self._event_matches(event, "delete"):
            self._delete_selected()
            event.accept()
            return
        super().keyPressEvent(event)

    def focus_search(self) -> None:
        self.search_input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search_input.selectAll()

    # ------------------------------------------------------------ show / hide
    def _reposition(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.center().x() - self.width() // 2
        y = geo.center().y() - self.height() // 2
        x = max(geo.left(), min(x, geo.right() - self.width()))
        y = max(geo.top(), min(y, geo.bottom() - self.height()))
        self.move(x, y)

    def show_manager(self) -> None:
        if not self.isVisible():
            self._previous_window = paste_service.remember_active_window()
        self._reposition()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.focus_search()
        if self.monitor is not None and self.monitor.backend.uses_qt:
            self.monitor.trigger()

    def hide_manager(self) -> None:
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.close()
        self.hide()

    def toggle_manager(self) -> None:
        if self.isVisible() and self.isActiveWindow():
            self.hide_manager()
        else:
            self.show_manager()

    def quit_app(self) -> None:
        self._allow_close = True
        self.hide()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        if self._allow_close:
            event.accept()
            return
        event.ignore()
        self.hide_manager()

    # ------------------------------------------------------------- dragging
    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    # ---------------------------------------------------------- search event
    def eventFilter(self, watched, event) -> bool:  # type: ignore[no-untyped-def]
        if watched is self.search_input and event.type() == QEvent.Type.Resize:
            self._position_search_children()
        return super().eventFilter(watched, event)

    def _position_search_children(self) -> None:
        h = self.search_input.height()
        self.search_icon.move(14, (h - self.search_icon.height()) // 2)
        self.clear_btn.move(self.search_input.width() - self.clear_btn.width() - 7, (h - self.clear_btn.height()) // 2)

    def _on_search_text_changed(self, text: str) -> None:
        self.clear_btn.setVisible(bool(text))
        self._search_timer.start()

    def _on_search_changed(self) -> None:
        if not self._alive:
            return
        self._refresh(reset=True)

    # ---------------------------------------------------------------- capture
    def _store_image(self, payload: bytes) -> Path | None:
        images_dir = data_dir() / "images"
        try:
            images_dir.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256(payload).hexdigest()[:32]
            path = images_dir / f"{digest}.png"
            if not path.exists():
                path.write_bytes(payload)
            return path
        except OSError:
            logger.exception("could not store image")
            return None

    def _on_captured(self, kind: str, payload) -> None:
        if not self._alive:
            return
        try:
            if kind == "image":
                if not self.settings.save_images:
                    return
                image_path = self._store_image(payload)
                if image_path is None:
                    return
                _, is_new = self.db.add_item(
                    KIND_IMAGE, "", image_path=str(image_path), size=len(payload)
                )
            else:
                text = payload if isinstance(payload, str) else str(payload)
                if not text or not text.strip():
                    return
                excluded = self.settings.normalized_excluded()
                if excluded:
                    window_class = active_window_class()
                    if app_matches_excluded(window_class, excluded):
                        return
                kind_name = detector.detect_kind(text)
                _, is_new = self.db.add_item(
                    kind_name, text, size=len(text.encode("utf-8", "ignore"))
                )
            removed = self.db.trim(self.settings.max_items)
            if removed:
                self._purge_orphan_images()
                self._update_counter()
            if is_new:
                self._update_counter()
            self._refresh(reset=True)
        except Exception:
            logger.exception("capture failed")

    # ---------------------------------------------------------------- history
    def _refresh(self, reset: bool = True) -> None:
        if not reset:
            self._load_more()
            return
        for card in self._cards.values():
            self.list_layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()
        self._items.clear()
        self._offset = 0
        self._has_more = True
        self._selected_id = None
        self._selected_card = None
        self._load_more()
        self.list_scroll.verticalScrollBar().setValue(0)
        self._update_empty()

    def _fetch(self, query: str, kind: str | None, limit: int, offset: int) -> list[ClipboardItem]:
        if query:
            return self.db.search(query, kind=kind, limit=limit, offset=offset)
        return self.db.list_items(kind=kind, limit=limit, offset=offset)

    def _load_more(self) -> None:
        if not self._alive or self._loading or not self._has_more:
            return
        self._loading = True
        try:
            query = self.search_input.text().strip()
            items = self._fetch(query, self._category, PAGE_SIZE, self._offset)
            self._offset += len(items)
            if len(items) < PAGE_SIZE:
                self._has_more = False
            insert_at = self.list_layout.count() - 1  # before stretch
            for item in items:
                card = ClipboardCard(item, self.settings.show_timestamps, self.list_content)
                card.copy_requested.connect(self._copy_item)
                card.pin_requested.connect(self._toggle_pin)
                card.paste_requested.connect(self._paste_item)
                card.selected.connect(self._on_card_selected)
                self.list_layout.insertWidget(insert_at, card)
                insert_at += 1
                self._cards[item.id] = card
                self._items.append(item)
        finally:
            self._loading = False
        self._update_empty()
        QTimer.singleShot(0, self._check_fill)

    def _check_fill(self) -> None:
        if not self._has_more or self.stack.currentWidget() is not self.list_scroll:
            return
        bar = self.list_scroll.verticalScrollBar()
        if bar.maximum() == 0:
            self._load_more()

    def _on_scroll(self, value: int) -> None:
        bar = self.list_scroll.verticalScrollBar()
        if bar.maximum() - value <= 240:
            self._load_more()

    def _update_empty(self) -> None:
        if self._items:
            self.stack.setCurrentWidget(self.list_scroll)
            return
        query = self.search_input.text().strip()
        if query:
            self.empty_title.setText("No results")
            self.empty_hint.setText("Try a different search or category.")
        elif self._category:
            self.empty_title.setText("Nothing here yet")
            self.empty_hint.setText("Copy something that matches this category.")
        else:
            self.empty_title.setText("Clipboard is empty")
            self.empty_hint.setText("Copy text, links, code or images and they will appear here.")
        self.stack.setCurrentWidget(self.empty_widget)

    def _refresh_timestamps(self) -> None:
        for card in self._cards.values():
            card.refresh_meta()

    def _update_counter(self) -> None:
        pal = theme.palette()
        total = self.db.count()
        self.counter_badge.setPixmap(icons.check_badge(26, pal["accent"]))
        self.counter_text.setText(
            f'<span style="color:{pal["text"]}; font-weight:600; font-size:13px;">{total} History</span><br>'
            f'<span style="color:{pal["muted"]}; font-size:11px;">was saved</span>'
        )

    def _purge_orphan_images(self) -> None:
        images_dir = data_dir() / "images"
        if not images_dir.exists():
            return
        keep = self.db.image_paths()
        for path in images_dir.glob("*.png"):
            if str(path) not in keep:
                try:
                    path.unlink()
                except OSError:
                    pass

    def clear_history(self, keep_pinned: bool = False) -> None:
        self.db.clear_all(keep_pinned=keep_pinned)
        self._purge_orphan_images()
        self._refresh(reset=True)
        self._update_counter()

    # ---------------------------------------------------------------- actions
    def _on_card_selected(self, item: ClipboardItem, card: ClipboardCard) -> None:
        if self._selected_card is not None and self._selected_card is not card:
            self._selected_card.set_selected(False)
        self._selected_card = card
        self._selected_id = item.id
        card.set_selected(True)

    def _copy_item(self, item: ClipboardItem) -> None:
        ok = False
        try:
            if item.kind == KIND_IMAGE:
                if not item.image_path or not Path(item.image_path).exists():
                    ok = False
                else:
                    data = Path(item.image_path).read_bytes()
                    if self.monitor is not None:
                        self.monitor.suppress("image", data)
                    ok = self.backend.copy_image(data)
            else:
                if self.monitor is not None:
                    self.monitor.suppress("text", item.content)
                ok = self.backend.copy_text(item.content)
        except OSError:
            ok = False
        card = self._cards.get(item.id)
        if card is not None:
            card.flash_copied(ok)
        if ok:
            self._show_notice("Copied to clipboard")
        else:
            self._show_notice("Could not copy. Install xclip (X11) or wl-clipboard (Wayland).")

    def _copy_selected(self) -> None:
        if self._selected_id is None:
            return
        card = self._cards.get(self._selected_id)
        if card is not None:
            self._copy_item(card.item)

    # ------------------------------------------------------------------ paste
    def _paste_item(self, item: ClipboardItem) -> None:
        """Copy the exact item text, hide, then send Ctrl+V to the previous app."""
        if item.kind == KIND_IMAGE:
            # Image paste injection is not supported; plain copy still works.
            self._copy_item(item)
            return
        card = self._cards.get(item.id)
        text = item.content
        try:
            if self.monitor is not None:
                self.monitor.suppress("text", text)
            copied = self.backend.copy_text(text)
        except OSError:
            copied = False
        if not copied:
            if card is not None:
                card.flash_copied(False)
            self._show_notice("Could not copy. Install xclip (X11) or wl-clipboard (Wayland).")
            return
        tool = paste_service.detect_injector()
        if tool is None:
            status = paste_service.describe_paste_status()
            logger.info("paste fallback: no backend (session=%s)", status.session_label)
            if card is not None:
                card.flash_copied(True)
            self._notify(paste_service.fallback_message(status))
            return
        logger.info("paste: backend=%s", tool)
        target = self._previous_window
        self.hide_manager()
        QTimer.singleShot(self._paste_delay_ms, lambda: self._start_injection(tool, target))

    def _start_injection(self, tool: str, target: str) -> None:
        if not self._alive:
            return
        self._last_paste_hidden = not self.isVisible()
        worker = threading.Thread(
            target=self._inject_worker, args=(tool, target), name="liderclip-paste", daemon=True
        )
        worker.start()

    def _inject_worker(self, tool: str, target: str) -> None:
        ok = False
        try:
            ok = paste_service.inject_paste(tool, target)
        except Exception:
            logger.exception("paste injection failed")
            ok = False
        if not self._alive:
            return
        try:
            self._bridge.paste_finished.emit(ok)
        except RuntimeError:
            pass

    def _on_paste_finished(self, ok: bool) -> None:
        if ok:
            self._notify("Pasted into active application")
        else:
            logger.info("paste injection did not succeed, showing manual fallback")
            self._notify(f"{paste_service.FALLBACK_MESSAGE} Automatic paste did not work.")

    def paste_status(self) -> paste_service.PasteStatus:
        """Session and paste backend details for the Settings window."""
        return paste_service.describe_paste_status()

    def _delete_selected(self) -> None:
        if self._selected_id is None:
            return
        item_id = self._selected_id
        card = self._cards.pop(item_id, None)
        if card is None:
            return
        was_image = card.item.kind == KIND_IMAGE
        self.db.delete(item_id)
        self._items = [i for i in self._items if i.id != item_id]
        self.list_layout.removeWidget(card)
        card.deleteLater()
        self._selected_id = None
        self._selected_card = None
        if was_image:
            self._purge_orphan_images()
        self._update_counter()
        self._update_empty()
        QTimer.singleShot(0, self._check_fill)

    def _toggle_pin(self, item: ClipboardItem) -> None:
        new_state = not item.pinned
        self.db.set_pinned(item.id, new_state)
        self._refresh(reset=True)

    def _set_category(self, kind: str | None) -> None:
        self._category = kind
        self.category_btn.set_category(kind)
        self._refresh(reset=True)

    def _show_category_menu(self) -> None:
        pal = theme.palette()
        menu = QMenu(self)
        menu.setWindowFlags(
            menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint
        )
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        entries: list[tuple[str | None, str, str]] = [(None, "All", "grid")]
        entries += [(kind, KIND_LABELS[kind], icons.KIND_ICONS[kind]) for kind in ALL_KINDS]
        for kind, label, icon_name in entries:
            active = (self._category or None) == kind
            action = menu.addAction(
                icons.icon("check" if active else icon_name, 16, pal["accent"] if active else pal["textSecondary"]),
                label,
            )
            action.setData(kind)
            action.triggered.connect(lambda checked=False, k=kind: self._set_category(k))
        menu.ensurePolished()
        hint = menu.sizeHint()
        pos = self.category_btn.mapToGlobal(QPoint(0, 0))
        menu.exec(QPoint(pos.x(), pos.y() - hint.height() - 6))

    # ---------------------------------------------------------------- notice
    def _show_notice(self, text: str) -> None:
        self.notice.setText(text)
        self.notice.setFixedWidth(min(self.panel.width() - 48, 380))
        self.notice.adjustSize()
        x = max(16, (self.panel.width() - self.notice.width()) // 2)
        y = self.panel.height() - self.notice.height() - (_FLOAT_INSET + _FLOAT_HEIGHT + _FLOAT_GAP)
        self.notice.move(x, y)
        self.notice.show()
        self.notice.raise_()
        self._notice_timer.start(2400)

    def _hide_notice(self) -> None:
        self.notice.hide()

    def _notify(self, text: str) -> None:
        """Show a notice; use the tray bubble when the window is hidden."""
        self._show_notice(text)
        if not self.isVisible() and self._tray is not None:
            try:
                self._tray.showMessage(
                    APP_NAME, text, QSystemTrayIcon.MessageIcon.Information, 2400
                )
            except Exception:
                pass

    # -------------------------------------------------------------- settings
    def apply_settings(self, initial: bool = False) -> None:
        """Re-apply settings after the dialog changed them."""
        self._apply_local_shortcuts()
        if self._active_shortcuts != self.settings.shortcuts:
            self._active_shortcuts = dict(self.settings.shortcuts)
            self._hotkey_failures.clear()
            self._hotkeys.apply(self.settings.shortcuts)
        if self._applied_theme != self.settings.theme:
            self._applied_theme = self.settings.theme
            app = QApplication.instance()
            if app is not None:
                theme.apply_theme(app, self.settings.theme)
            self._restyle_chrome()
            self._apply_window_size()
        self.db.purge_older_than(self.settings.auto_clear_days)
        self.db.trim(self.settings.max_items)
        if not initial:
            self._update_counter()
        self._refresh(reset=True)

    def _restyle_chrome(self) -> None:
        pal = theme.palette()
        self._shadow.setColor(theme.parse_color(pal["windowShadow"]))
        self._float_shadow.setColor(theme.parse_color(pal["shadow"]))
        self.search_icon.setPixmap(icons.icon_pixmap("search", 17, pal["muted"], 2.0))
        self.search_icon.adjustSize()
        self.clear_btn.set_icon("x", pal["muted"])
        self.gear_btn.set_icon("gear", pal["icon"])
        self.category_btn._restyle()
        self.empty_icon.setPixmap(icons.icon_pixmap("clipboard", 44, pal["muted"], 2.0))

    def hotkey_status_text(self) -> str:
        mode = self._hotkeys.mode
        if mode == "wayland":
            return (
                "Wayland: bind `liderclip --toggle` in your desktop keyboard settings "
                "to open LiderClip from anywhere."
            )
        if mode == "x11":
            if self._hotkey_failures:
                names = ", ".join(sorted(self._hotkey_failures))
                return f"Could not register the global shortcut ({names}). Another app may use it."
            return "Global shortcut is active."
        return "Global shortcuts are not available in this session."

    def _on_hotkey(self, action: str) -> None:
        if action == "toggle":
            self.toggle_manager()

    def _on_hotkey_failed(self, action: str) -> None:
        self._hotkey_failures.add(action)
        logger.warning("global hotkey could not be registered: %s", action)

    def open_settings(self) -> None:
        from ui.settings_dialog import SettingsDialog

        if self._settings_dialog is None:
            self._settings_dialog = SettingsDialog(self)
        self._settings_dialog.refresh_from_settings()
        self._settings_dialog.show()
        self._settings_dialog.raise_()
        self._settings_dialog.activateWindow()

    def shutdown(self) -> None:
        if not self._alive:
            return
        self._alive = False
        self._search_timer.stop()
        self._refresh_timer.stop()
        self._notice_timer.stop()
        self._hotkeys.stop()
        if self._settings_dialog is not None:
            self._settings_dialog.close()
        if self.monitor is not None:
            try:
                self.monitor.captured.disconnect(self._on_captured)
            except (RuntimeError, TypeError):
                pass
            self.monitor.stop()
        self.db.close()
