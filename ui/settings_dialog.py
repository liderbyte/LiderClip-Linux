"""Settings dialog for LiderClip."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from services import autostart, paste as paste_service
from settings.settings import (
    APP_NAME,
    APP_VERSION,
    SHORTCUT_LABELS,
    TAGLINE,
    THEMES,
    Settings,
)
from ui import icons, theme
from ui.widgets import IconButton, ToggleSwitch, asset_pixmap

_THEME_LABELS = {"dark": "Dark", "amoled": "AMOLED Black", "light": "Light"}
_SHORTCUT_ORDER = ("toggle", "search", "copy", "delete", "close")


class SettingsDialog(QDialog):
    """Frameless rounded settings panel."""

    def __init__(self, window) -> None:  # type: ignore[no-untyped-def]
        super().__init__(window)
        self._window = window
        self.settings: Settings = window.settings
        self._drag_offset: QPoint | None = None
        self._loading = True

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(False)
        self.setWindowTitle(f"{APP_NAME} Settings")

        self._build_ui()
        self._loading = False
        self.refresh_from_settings()
        height = 740
        screen = self.screen()
        if screen is not None:
            height = max(520, min(height, screen.availableGeometry().height() - 70))
        self.resize(560, height)

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        pal = theme.palette()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(0)

        self.panel = QFrame(self)
        self.panel.setObjectName("panel")
        outer.addWidget(self.panel)

        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        # Header
        head = QHBoxLayout()
        head.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Settings", self.panel)
        title.setObjectName("dialogTitle")
        title.setFont(theme.font(21, QFont.Weight.Bold))
        subtitle = QLabel("Your Clipboard. Your Privacy. Everything stays on this device.", self.panel)
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setFont(theme.font(12))
        titles.addWidget(title)
        titles.addWidget(subtitle)
        head.addLayout(titles, 1)
        self.close_btn = IconButton("x", 16, pal["textSecondary"], 32, "closeBtn", self.panel)
        self.close_btn.setToolTip("Close")
        self.close_btn.clicked.connect(self.close)
        head.addWidget(self.close_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(head)

        # Scroll content
        scroll = QScrollArea(self.panel)
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("settingsContent")
        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(0, 4, 8, 4)
        self.content_layout.setSpacing(14)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        self._build_general_section()
        self._build_appearance_section()
        self._build_paste_section()
        self._build_shortcuts_section()
        self._build_privacy_section()
        self._build_about_section()
        self.content_layout.addStretch(1)

        # Footer
        foot = QHBoxLayout()
        foot.addStretch(1)
        done = QPushButton("Done", self.panel)
        done.setObjectName("primaryBtn")
        done.setCursor(Qt.CursorShape.PointingHandCursor)
        done.setFont(theme.font(13, QFont.Weight.DemiBold))
        done.clicked.connect(self.close)
        foot.addWidget(done)
        layout.addLayout(foot)

    def _section(self, title: str) -> QVBoxLayout:
        frame = QFrame()
        frame.setObjectName("section")
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(12)
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        label.setFont(theme.font(11, QFont.Weight.Bold))
        box.addWidget(label)
        self.content_layout.addWidget(frame)
        return box

    def _row(self, title: str, hint: str, control: QWidget) -> QWidget:
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(12)
        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(2)
        label = QLabel(title)
        label.setObjectName("settingLabel")
        label.setFont(theme.font(14))
        label.setWordWrap(True)
        label.setMinimumWidth(0)
        texts.addWidget(label)
        if hint:
            sub = QLabel(hint)
            sub.setObjectName("settingHint")
            sub.setFont(theme.font(11))
            sub.setWordWrap(True)
            sub.setMinimumWidth(0)
            sub.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            texts.addWidget(sub)
        line.addLayout(texts, 1)
        control.setSizePolicy(control.sizePolicy().horizontalPolicy(), control.sizePolicy().verticalPolicy())
        line.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    # -------------------------------------------------------------- general
    def _build_general_section(self) -> None:
        box = self._section("GENERAL")

        self.autostart_switch = ToggleSwitch()
        self.autostart_switch.toggled.connect(self._on_autostart_toggled)
        box.addWidget(self._row("Launch on system startup", "Start LiderClip automatically when you log in", self.autostart_switch))

        self.minimized_switch = ToggleSwitch()
        self.minimized_switch.toggled.connect(self._on_minimized_toggled)
        box.addWidget(self._row("Start minimized", "Keep the window hidden in the system tray", self.minimized_switch))

        self.max_items_spin = QSpinBox()
        self.max_items_spin.setRange(10, 100_000)
        self.max_items_spin.setSingleStep(10)
        self.max_items_spin.setFixedWidth(110)
        self.max_items_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.max_items_spin.valueChanged.connect(self._on_max_items_changed)
        box.addWidget(self._row("Maximum history items", "Oldest items are removed first. Pinned items stay.", self.max_items_spin))

        self.auto_clear_spin = QSpinBox()
        self.auto_clear_spin.setRange(0, 3650)
        self.auto_clear_spin.setSpecialValueText("Never")
        self.auto_clear_spin.setSuffix(" days")
        self.auto_clear_spin.setFixedWidth(110)
        self.auto_clear_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.auto_clear_spin.valueChanged.connect(self._on_auto_clear_changed)
        box.addWidget(self._row("Automatic history cleanup", "Delete unpinned items older than this", self.auto_clear_spin))

        self.clear_exit_switch = ToggleSwitch()
        self.clear_exit_switch.toggled.connect(self._on_clear_exit_toggled)
        box.addWidget(self._row("Clear history on exit", "Erase all saved items when LiderClip quits", self.clear_exit_switch))

    # ----------------------------------------------------------- appearance
    def _build_appearance_section(self) -> None:
        box = self._section("APPEARANCE")
        self.theme_combo = QComboBox()
        for key in THEMES:
            self.theme_combo.addItem(_THEME_LABELS.get(key, key), key)
        self.theme_combo.setFixedWidth(150)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        box.addWidget(self._row("Theme", "Color style of the window", self.theme_combo))

        self.timestamps_switch = ToggleSwitch()
        self.timestamps_switch.toggled.connect(self._on_timestamps_toggled)
        box.addWidget(self._row("Show timestamps", "Show when each item was copied", self.timestamps_switch))

    # ---------------------------------------------------------------- paste
    def _build_paste_section(self) -> None:
        box = self._section("PASTE")
        self.paste_session_value = self._status_value_label()
        self.paste_available_value = self._status_value_label()
        self.paste_backend_value = self._status_value_label()
        self.paste_missing_value = self._status_value_label()
        box.addWidget(
            self._row("Detected session", "Display server and desktop", self.paste_session_value)
        )
        box.addWidget(
            self._row(
                "Automatic paste",
                "Sends Ctrl+V to the previous app when you click Paste",
                self.paste_available_value,
            )
        )
        box.addWidget(
            self._row("Active paste backend", "Tool used for automatic paste", self.paste_backend_value)
        )
        box.addWidget(
            self._row(
                "Missing dependencies",
                "Tools needed for automatic paste",
                self.paste_missing_value,
            )
        )
        self.paste_hint_value = QLabel("")
        self.paste_hint_value.setObjectName("settingHint")
        self.paste_hint_value.setFont(theme.font(11))
        self.paste_hint_value.setWordWrap(True)
        box.addWidget(self.paste_hint_value)

    def _status_value_label(self) -> QLabel:
        label = QLabel("")
        label.setObjectName("statusText")
        label.setFont(theme.font(12))
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return label

    # ------------------------------------------------------------ shortcuts
    def _build_shortcuts_section(self) -> None:
        box = self._section("KEYBOARD SHORTCUTS")
        self.shortcut_edits: dict[str, QKeySequenceEdit] = {}
        for action in _SHORTCUT_ORDER:
            edit = QKeySequenceEdit()
            edit.setMaximumSequenceLength(1)
            edit.setFixedWidth(160)
            edit.setClearButtonEnabled(False)
            edit.editingFinished.connect(lambda a=action: self._on_shortcut_edited(a))
            self.shortcut_edits[action] = edit
            box.addWidget(self._row(SHORTCUT_LABELS.get(action, action), "", edit))
        self.hotkey_status = QLabel("")
        self.hotkey_status.setObjectName("statusText")
        self.hotkey_status.setFont(theme.font(11))
        self.hotkey_status.setWordWrap(True)
        box.addWidget(self.hotkey_status)

    # -------------------------------------------------------------- privacy
    def _build_privacy_section(self) -> None:
        box = self._section("PRIVACY & DATA")
        note = QLabel(
            "LiderClip is 100% local. No cloud sync, no telemetry, no accounts and no network requests. "
            "Your clipboard history stays in a local SQLite database on this computer."
        )
        note.setObjectName("aboutText")
        note.setFont(theme.font(12))
        note.setWordWrap(True)
        box.addWidget(note)

        self.save_images_switch = ToggleSwitch()
        self.save_images_switch.toggled.connect(self._on_save_images_toggled)
        box.addWidget(self._row("Save copied images", "Store images you copy in the history", self.save_images_switch))

        apps_label = QLabel("Excluded applications")
        apps_label.setObjectName("settingLabel")
        apps_label.setFont(theme.font(14))
        box.addWidget(apps_label)
        apps_hint = QLabel(
            "One application per line (window class name, for example keepassxc or bitwarden). "
            "Clipboard changes copied from these apps are not saved."
        )
        apps_hint.setObjectName("settingHint")
        apps_hint.setFont(theme.font(11))
        apps_hint.setWordWrap(True)
        box.addWidget(apps_hint)
        self.excluded_edit = QPlainTextEdit()
        self.excluded_edit.setFixedHeight(84)
        self.excluded_edit.setPlaceholderText("keepassxc\nbitwarden")
        self._excluded_timer = QTimer(self)
        self._excluded_timer.setSingleShot(True)
        self._excluded_timer.setInterval(450)
        self._excluded_timer.timeout.connect(self._on_excluded_changed)
        self.excluded_edit.textChanged.connect(self._excluded_timer.start)
        box.addWidget(self.excluded_edit)

        clear_row = QWidget()
        line = QHBoxLayout(clear_row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        label = QLabel("Clear all history")
        label.setObjectName("settingLabel")
        label.setFont(theme.font(14))
        hint = QLabel("Delete every saved clipboard item, including pinned items")
        hint.setObjectName("settingHint")
        hint.setFont(theme.font(11))
        texts.addWidget(label)
        texts.addWidget(hint)
        line.addLayout(texts, 1)
        self.clear_btn = QPushButton("Clear history")
        self.clear_btn.setObjectName("dangerBtn")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setFont(theme.font(13, QFont.Weight.DemiBold))
        self.clear_btn.clicked.connect(self._on_clear_history)
        line.addWidget(self.clear_btn)
        box.addWidget(clear_row)

    # ---------------------------------------------------------------- about
    def _build_about_section(self) -> None:
        box = self._section("ABOUT")
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(14)
        logo = QLabel(row)
        logo.setFixedSize(60, 60)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = asset_pixmap("logo-icon.png", 60, 60)
        if pix.isNull():
            pix = icons.icon_pixmap("clipboard", 44, theme.palette()["accent"], 2.0)
        logo.setPixmap(pix)
        line.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        name = QLabel(f"{APP_NAME} {APP_VERSION}", row)
        name.setObjectName("aboutVersion")
        name.setFont(theme.font(18, QFont.Weight.Bold))
        tagline = QLabel(TAGLINE, row)
        tagline.setObjectName("aboutTagline")
        tagline.setFont(theme.font(13, QFont.Weight.DemiBold))
        about = QLabel(
            "Clipboard Manager for Linux. Local-first, offline, no tracking.\n"
            "Built with Python and Qt. Your clipboard never leaves this computer.",
            row,
        )
        about.setObjectName("aboutText")
        about.setFont(theme.font(12))
        about.setWordWrap(True)
        texts.addWidget(name)
        texts.addWidget(tagline)
        texts.addWidget(about)
        line.addLayout(texts, 1)
        box.addWidget(row)

    # ------------------------------------------------------------- loading
    def refresh_from_settings(self) -> None:
        self._loading = True
        s = self.settings
        self.autostart_switch.setCheckedSilent(autostart.is_autostart_enabled())
        self.minimized_switch.setCheckedSilent(s.start_minimized)
        self.max_items_spin.setValue(s.max_items)
        self.auto_clear_spin.setValue(s.auto_clear_days)
        self.clear_exit_switch.setCheckedSilent(s.clear_on_exit)
        index = self.theme_combo.findData(s.theme)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
        self.timestamps_switch.setCheckedSilent(s.show_timestamps)
        self.save_images_switch.setCheckedSilent(s.save_images)
        for action, edit in self.shortcut_edits.items():
            edit.setKeySequence(QKeySequence.fromString(s.shortcut(action), QKeySequence.SequenceFormat.PortableText))
        if self.excluded_edit.toPlainText().strip() != "\n".join(s.excluded_apps):
            self.excluded_edit.blockSignals(True)
            self.excluded_edit.setPlainText("\n".join(s.excluded_apps))
            self.excluded_edit.blockSignals(False)
        self._loading = False
        self._refresh_hotkey_status()
        self._update_paste_status()

    def _update_paste_status(self) -> None:
        status = self._window.paste_status()
        pal = theme.palette()
        self.paste_session_value.setText(status.session_label)
        self.paste_available_value.setText("Available" if status.available else "Not available")
        self.paste_available_value.setStyleSheet(
            f"color: {pal['accent'] if status.available else '#FFB020'}; font-size: 12px;"
        )
        self.paste_backend_value.setText(status.backend or "None (manual Ctrl+V)")
        self.paste_missing_value.setText(", ".join(status.missing) if status.missing else "None")
        if status.available:
            self.paste_hint_value.setText(
                "Automatic paste is ready. If the text does not appear, press Ctrl+V manually."
            )
        else:
            parts = [part for part in (status.detail, status.hint) if part]
            self.paste_hint_value.setText(" ".join(parts))

    def _refresh_hotkey_status(self) -> None:
        QTimer.singleShot(350, self._update_hotkey_status)

    def _update_hotkey_status(self) -> None:
        text = self._window.hotkey_status_text()
        self.hotkey_status.setText(text)
        pal = theme.palette()
        failed = "Could not" in text or "not available" in text
        self.hotkey_status.setStyleSheet(
            f"color: {'#FFB020' if failed else pal['muted']}; font-size: 11px;"
        )

    # ------------------------------------------------------------ handlers
    def _save_and_apply(self) -> None:
        self.settings.save()
        self._window.apply_settings()
        self._refresh_hotkey_status()

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        ok = autostart.set_autostart(checked)
        if not ok:
            self.autostart_switch.setCheckedSilent(not checked)
            QMessageBox.warning(self, APP_NAME, "Could not change the autostart entry.\nCheck permissions in ~/.config/autostart.")
            return
        self.settings.autostart = checked
        self.settings.save()

    def _on_minimized_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.settings.start_minimized = checked
        self.settings.save()

    def _on_max_items_changed(self, value: int) -> None:
        if self._loading:
            return
        self.settings.max_items = int(value)
        self._save_and_apply()

    def _on_auto_clear_changed(self, value: int) -> None:
        if self._loading:
            return
        self.settings.auto_clear_days = int(value)
        self._save_and_apply()

    def _on_clear_exit_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.settings.clear_on_exit = checked
        self.settings.save()

    def _on_theme_changed(self, _index: int) -> None:
        if self._loading:
            return
        value = self.theme_combo.currentData()
        if value:
            self.settings.theme = str(value)
            self._save_and_apply()
            self._restyle_dialog()

    def _restyle_dialog(self) -> None:
        pal = theme.palette()
        self.close_btn.set_icon("x", pal["textSecondary"])
        self._update_hotkey_status()
        self._update_paste_status()

    def _on_timestamps_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.settings.show_timestamps = checked
        self._save_and_apply()

    def _on_save_images_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.settings.save_images = checked
        self.settings.save()

    def _on_shortcut_edited(self, action: str) -> None:
        if self._loading:
            return
        edit = self.shortcut_edits[action]
        text = edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        if not text:
            # Empty means "keep the previous shortcut".
            edit.setKeySequence(
                QKeySequence.fromString(self.settings.shortcut(action), QKeySequence.SequenceFormat.PortableText)
            )
            return
        if text == self.settings.shortcut(action):
            return
        self.settings.shortcuts[action] = text
        self._save_and_apply()

    def _on_excluded_changed(self) -> None:
        if self._loading:
            return
        lines = [line.strip().lower() for line in self.excluded_edit.toPlainText().splitlines()]
        cleaned: list[str] = []
        for line in lines:
            if line and line not in cleaned:
                cleaned.append(line)
        if cleaned == self.settings.excluded_apps:
            return
        self.settings.excluded_apps = cleaned
        self.settings.save()

    def _on_clear_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "Clear history",
            "Delete all clipboard history?\nPinned items are removed too. This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._window.clear_history(keep_pinned=False)
            self._update_hotkey_status()

    # ------------------------------------------------------------ dragging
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

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        parent = self.parentWidget()
        if parent is not None:
            geo = parent.frameGeometry()
            self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)
