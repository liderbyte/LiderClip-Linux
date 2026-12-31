"""Headless UI smoke tests (offscreen Qt platform)."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("DISPLAY", None)
os.environ.pop("WAYLAND_DISPLAY", None)

_TMP = tempfile.TemporaryDirectory(prefix="liderclip-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP.name, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP.name, "data")
os.environ["XDG_CACHE_HOME"] = os.path.join(_TMP.name, "cache")

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QEnterEvent, QImage, QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.clipboard import BaseBackend, ClipboardMonitor, payload_hash  # noqa: E402
from database import Database  # noqa: E402
from settings.settings import Settings  # noqa: E402
from services import paste as paste_service  # noqa: E402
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


def hover(card, inside=True):
    if inside:
        point = QPointF(10, 10)
        event = QEnterEvent(point, point, point)
        card.enterEvent(event)
    else:
        card.leaveEvent(QEvent(QEvent.Type.Leave))
    _APP.processEvents()


def wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        _APP.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    _APP.processEvents()
    return predicate()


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
        self.window._paste_delay_ms = 0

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

    def test_default_theme_is_amoled(self):
        fresh = Settings(Path(self.tmp.name) / "fresh-settings.json")
        self.assertEqual(fresh.theme, "amoled")
        self.assertEqual(theme.palette("amoled")["panelBottom"], "rgba(0, 0, 0, 255)")

    def test_settings_selector_shows_amoled_black(self):
        self.window.open_settings()
        _APP.processEvents()
        dialog = self.window._settings_dialog
        self.assertEqual(dialog.theme_combo.currentData(), "amoled")
        self.assertEqual(dialog.theme_combo.currentText(), "AMOLED Black")
        labels = [dialog.theme_combo.itemText(i) for i in range(dialog.theme_combo.count())]
        self.assertEqual(labels, ["Dark", "AMOLED Black", "Light"])
        dialog.close()

    # ----------------------------------------------------------- hover paste
    def test_paste_button_hidden_initially(self):
        self._capture("text", "paste me")
        card = list(self.window._cards.values())[0]
        self.assertIsNotNone(card.paste_btn)
        self.assertTrue(card.paste_btn.isHidden())
        self.assertEqual(card.paste_btn.toolTip(), "Paste into active application")

    def test_paste_button_visible_on_hover_and_hidden_on_leave(self):
        self._capture("text", "hover me")
        card = list(self.window._cards.values())[0]
        hover(card, True)
        self.assertFalse(card.paste_btn.isHidden())
        self.assertFalse(card.pin_btn.isHidden())
        hover(card, False)
        self.assertTrue(card.paste_btn.isHidden())
        self.assertTrue(card.pin_btn.isHidden())

    def test_pinned_card_keeps_pin_visible_after_leave(self):
        self._capture("text", "pinned item")
        item = self.window._items[0]
        card = self.window._cards[item.id]
        hover(card, True)
        card.pin_btn.click()
        _APP.processEvents()
        card = self.window._cards[item.id]
        self.assertTrue(self.db.get(item.id).pinned)
        hover(card, True)
        hover(card, False)
        self.assertFalse(card.pin_btn.isHidden())
        self.assertTrue(card.paste_btn.isHidden())

    def test_image_card_has_no_paste_button(self):
        self._capture("image", PNG_BYTES)
        card = list(self.window._cards.values())[0]
        self.assertIsNone(card.paste_btn)
        hover(card, True)
        self.assertFalse(card.copy_btn.isHidden())

    def test_paste_copies_exact_text_and_suppresses_monitor(self):
        exact = "line one\n  line two with spaces  "
        self._capture("text", exact)
        card = list(self.window._cards.values())[0]
        self.assertEqual(card.item.content, exact)
        calls = []
        original_detect = paste_service.detect_injector
        original_inject = paste_service.inject_paste
        paste_service.detect_injector = lambda: "xdotool"
        paste_service.inject_paste = lambda tool, target="": calls.append((tool, target)) or True
        try:
            self.window.show_manager()
            _APP.processEvents()
            card.paste_btn.click()
            self.assertTrue(
                wait_until(lambda: len(calls) == 1 and self.window.notice.text() != "")
            )
        finally:
            paste_service.detect_injector = original_detect
            paste_service.inject_paste = original_inject
        self.assertEqual(self.backend.copied, [("text", exact)])
        self.assertIn(payload_hash("text", exact), self.monitor._suppressed)
        self.assertEqual(calls[0][0], "xdotool")
        self.assertFalse(self.window.isVisible())
        self.assertTrue(self.window._last_paste_hidden)
        self.assertEqual(self.window.notice.text(), "Pasted into active application")

    def test_window_hides_before_injection_runs(self):
        self._capture("text", "hide first")
        card = list(self.window._cards.values())[0]
        seen = []
        original_detect = paste_service.detect_injector
        original_inject = paste_service.inject_paste
        paste_service.detect_injector = lambda: "xdotool"

        def fake_inject(tool, target=""):
            seen.append(self.window.isVisible())
            return True

        paste_service.inject_paste = fake_inject
        try:
            self.window.show_manager()
            _APP.processEvents()
            self.assertTrue(self.window.isVisible())
            card.paste_btn.click()
            # Hidden synchronously before the delayed injection is scheduled.
            self.assertFalse(self.window.isVisible())
            self.assertTrue(wait_until(lambda: len(seen) == 1))
        finally:
            paste_service.detect_injector = original_detect
            paste_service.inject_paste = original_inject
        self.assertEqual(seen, [False])
        self.assertTrue(self.window._last_paste_hidden)

    def test_paste_without_injector_shows_truthful_fallback(self):
        self._capture("text", "fallback text")
        card = list(self.window._cards.values())[0]
        original_detect = paste_service.detect_injector
        original_inject = paste_service.inject_paste
        called = []
        paste_service.detect_injector = lambda: None
        paste_service.inject_paste = lambda *a, **k: called.append(1) or True
        try:
            self.window.show_manager()
            _APP.processEvents()
            card.paste_btn.click()
            _APP.processEvents()
        finally:
            paste_service.detect_injector = original_detect
            paste_service.inject_paste = original_inject
        self.assertEqual(self.backend.copied, [("text", "fallback text")])
        self.assertEqual(called, [])
        self.assertTrue(self.window.isVisible())
        self.assertTrue(self.window.notice.text().startswith("Copied — press Ctrl+V to paste manually."))

    def test_failed_injection_shows_fallback_not_success(self):
        self._capture("text", "blocked paste")
        card = list(self.window._cards.values())[0]
        original_detect = paste_service.detect_injector
        original_inject = paste_service.inject_paste
        paste_service.detect_injector = lambda: "xdotool"
        paste_service.inject_paste = lambda tool, target="": False
        try:
            self.window.show_manager()
            _APP.processEvents()
            card.paste_btn.click()
            self.assertTrue(wait_until(lambda: self.window.notice.text() != ""))
        finally:
            paste_service.detect_injector = original_detect
            paste_service.inject_paste = original_inject
        self.assertTrue(self.window.notice.text().startswith("Copied — press Ctrl+V to paste manually."))
        self.assertIn("Automatic paste did not work", self.window.notice.text())
        self.assertNotIn("Pasted", self.window.notice.text())

    def test_copy_button_still_works_with_paste_button(self):
        self._capture("text", "copy still works")
        card = list(self.window._cards.values())[0]
        hover(card, True)
        card.copy_btn.click()
        _APP.processEvents()
        self.assertEqual(self.backend.copied, [("text", "copy still works")])

    def test_settings_shows_paste_backend_status(self):
        self.window.open_settings()
        _APP.processEvents()
        dialog = self.window._settings_dialog
        status = self.window.paste_status()
        self.assertEqual(dialog.paste_session_value.text(), status.session_label)
        self.assertIn(dialog.paste_available_value.text(), ("Available", "Not available"))
        self.assertTrue(dialog.paste_backend_value.text())
        self.assertTrue(dialog.paste_missing_value.text())
        self.assertTrue(dialog.paste_hint_value.text())
        dialog.close()

    def test_paste_stays_in_window_and_reports_status_when_backend_missing(self):
        self._capture("text", "status text")
        card = list(self.window._cards.values())[0]
        original_detect = paste_service.detect_injector
        paste_service.detect_injector = lambda: None
        try:
            self.window.show_manager()
            _APP.processEvents()
            card.paste_btn.click()
            _APP.processEvents()
        finally:
            paste_service.detect_injector = original_detect
        self.assertEqual(self.backend.copied, [("text", "status text")])
        self.assertTrue(self.window.isVisible())
        self.assertFalse(self.window.notice.text().startswith("Pasted"))
        self.assertIn("manually", self.window.notice.text())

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
