"""Headless UI smoke tests (offscreen Qt platform)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("DISPLAY", None)
os.environ.pop("WAYLAND_DISPLAY", None)

_TMP = tempfile.TemporaryDirectory(prefix="liderclip-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP.name, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP.name, "data")
os.environ["XDG_CACHE_HOME"] = os.path.join(_TMP.name, "cache")

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.clipboard import BaseBackend, ClipboardMonitor  # noqa: E402
from database import Database  # noqa: E402
from settings.settings import Settings  # noqa: E402
from ui import theme  # noqa: E402
from ui.window import MainWindow  # noqa: E402

_APP = QApplication.instance() or QApplication(sys.argv[:1])


def _make_png() -> bytes:
    image = QImage(16, 16, QImage.Format.Format_ARGB32)
    image.fill(QColor(59, 130, 246))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(data)


PNG_BYTES = _make_png()


def send_key(widget, key, modifiers=Qt.KeyboardModifier.NoModifier):
    event = QKeyEvent(QEvent.Type.KeyPress, key, modifiers)
    QApplication.sendEvent(widget, event)
    _APP.processEvents()


class FakeBackend(BaseBackend):
    name = "fake"
    poll_interval = 5.0

    def __init__(self):
        self.copied = []

    def read_clipboard(self):
        return None, None

    def copy_text(self, text):
        self.copied.append(("text", text))
        return True

    def copy_image(self, png):
        self.copied.append(("image", png))
        return True


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = Settings(Path(self.tmp.name) / "settings.json")
        self.db = Database(Path(self.tmp.name) / "history.db")
        self.backend = FakeBackend()
        self.monitor = ClipboardMonitor(self.backend)
        theme.apply_theme(_APP, self.settings.theme)
        self.window = MainWindow(self.db, self.settings, self.backend, self.monitor)

    def tearDown(self):
        self.window.shutdown()
        self.window.deleteLater()
        _APP.processEvents()

    def _capture(self, kind, payload):
        self.window._on_captured(kind, payload)
        _APP.processEvents()

    def test_capture_creates_card_and_counter(self):
        self._capture("text", "Hello LiderClip")
        self.assertEqual(len(self.window._items), 1)
        self.assertEqual(self.db.count(), 1)
        self.assertIn("1 History", self.window.counter_text.text())
        card = self.window._cards[self.window._items[0].id]
        self.assertEqual(card.item.preview, "Hello LiderClip")
        self.assertTrue(self.window.stack.currentWidget() is self.window.list_scroll)

    def test_detects_kind_on_capture(self):
        self._capture("text", "https://github.com/liderclip")
        self._capture("text", "sudo apt install liderclip")
        self._capture("text", "/home/user/project/file.py")
        self._capture("text", "plain words here")
        kinds = {item.content: item.kind for item in self.window._items}
        self.assertEqual(kinds["https://github.com/liderclip"], "link")
        self.assertEqual(kinds["sudo apt install liderclip"], "code")
        self.assertEqual(kinds["/home/user/project/file.py"], "path")
        self.assertEqual(kinds["plain words here"], "text")

    def test_duplicate_capture_is_not_added_twice(self):
        self._capture("text", "same")
        self._capture("text", "same")
        self.assertEqual(self.db.count(), 1)
        self.assertEqual(len(self.window._items), 1)

    def test_search_filters_and_empty_state(self):
        self._capture("text", "alpha content")
        self._capture("text", "beta content")
        self._capture("text", "https://gamma.example")
        self.window.search_input.setText("beta")
        self.window._on_search_changed()
        _APP.processEvents()
        self.assertEqual([i.content for i in self.window._items], ["beta content"])
        self.window.search_input.setText("no-such-entry")
        self.window._on_search_changed()
        _APP.processEvents()
        self.assertEqual(self.window._items, [])
        self.assertIs(self.window.stack.currentWidget(), self.window.empty_widget)
        self.assertEqual(self.window.empty_title.text(), "No results")
        self.window.search_input.setText("")
        self.window._on_search_changed()
        _APP.processEvents()
        self.assertEqual(len(self.window._items), 3)

    def test_category_filter(self):
        self._capture("text", "https://github.com/liderclip")
        self._capture("text", "just text")
        self.window._set_category("link")
        _APP.processEvents()
        self.assertEqual(len(self.window._items), 1)
        self.assertEqual(self.window._items[0].kind, "link")
        self.assertIn("Category: Link", self.window.category_btn.text())
        self.window._set_category(None)
        _APP.processEvents()
        self.assertEqual(len(self.window._items), 2)

    def test_copy_button_copies_to_backend(self):
        self._capture("text", "copy me")
        card = list(self.window._cards.values())[0]
        card.copy_btn.click()
        _APP.processEvents()
        self.assertEqual(self.backend.copied, [("text", "copy me")])
        self.assertIn("Copied", self.window.notice.text())

    def test_copy_image_reads_file(self):
        self._capture("image", PNG_BYTES)
        item = self.window._items[0]
        self.assertEqual(item.kind, "image")
        self.assertTrue(Path(item.image_path).exists())
        card = self.window._cards[item.id]
        card.copy_btn.click()
        _APP.processEvents()
        self.assertEqual(self.backend.copied, [("image", PNG_BYTES)])

    def test_keyboard_copy_and_delete_selected(self):
        self._capture("text", "first")
        self._capture("text", "second")
        card = list(self.window._cards.values())[0]
        card.selected.emit(card.item, card)
        _APP.processEvents()
        self.window.setFocus()
        send_key(self.window, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.backend.copied, [("text", card.item.content)])
        count_before = self.db.count()
        send_key(self.window, Qt.Key.Key_Delete)
        self.assertEqual(self.db.count(), count_before - 1)
        self.assertEqual(len(self.window._items), 1)

    def test_escape_hides_window(self):
        self.window.show_manager()
        _APP.processEvents()
        self.assertTrue(self.window.isVisible())
        send_key(self.window, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())

    def test_pin_moves_item_to_top(self):
        self._capture("text", "one")
        self._capture("text", "two")
        oldest = self.window._items[-1]
        self.window._toggle_pin(oldest)
        _APP.processEvents()
        self.assertTrue(self.db.get(oldest.id).pinned)
        self.assertEqual(self.window._items[0].id, oldest.id)

    def test_excluded_application_is_not_saved(self):
        import ui.window as window_module

        self.settings.excluded_apps = ["keepassxc"]
        original = window_module.active_window_class
        window_module.active_window_class = lambda: "keepassxc"
        try:
            self._capture("text", "secret password")
            self._capture("text", "https://example.com")
        finally:
            window_module.active_window_class = original
        self.assertEqual(self.db.count(), 0)
        self.assertEqual(self.window._items, [])

    def test_max_items_is_enforced(self):
        self.settings.max_items = 10
        for i in range(15):
            self._capture("text", f"entry {i}")
        self.assertEqual(self.db.count(), 10)

    def test_clear_history(self):
        self._capture("text", "a")
        self._capture("image", PNG_BYTES)
        self.window.clear_history()
        _APP.processEvents()
        self.assertEqual(self.db.count(), 0)
        images = list((Path(os.environ["XDG_DATA_HOME"]) / "liderclip" / "images").glob("*.png"))
        self.assertEqual(images, [])
        self.assertIs(self.window.stack.currentWidget(), self.window.empty_widget)

    def test_theme_switch(self):
        self._capture("text", "themed")
        for name in ("light", "amoled", "dark"):
            self.settings.theme = name
            self.window.apply_settings()
            _APP.processEvents()
            self.assertEqual(theme.current_theme(), name)
        self.assertEqual(theme.current_theme(), "dark")

    def test_settings_dialog_opens_and_applies(self):
        self.window.open_settings()
        _APP.processEvents()
        dialog = self.window._settings_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.isVisible())
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("light"))
        _APP.processEvents()
        self.assertEqual(self.settings.theme, "light")
        self.assertEqual(theme.current_theme(), "light")
        dialog.max_items_spin.setValue(123)
        _APP.processEvents()
        self.assertEqual(self.settings.max_items, 123)
        dialog.excluded_edit.setPlainText("keepassxc\nBitwarden")
        dialog._on_excluded_changed()
        self.assertEqual(self.settings.excluded_apps, ["keepassxc", "bitwarden"])
        dialog.close()

    def test_toggle_window(self):
        self.window.show_manager()
        _APP.processEvents()
        self.window.hide_manager()
        _APP.processEvents()
        self.assertFalse(self.window.isVisible())
        self.window.toggle_manager()
        _APP.processEvents()
        self.assertTrue(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
