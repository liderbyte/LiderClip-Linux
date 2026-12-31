import os
import sys
import threading
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.clipboard import BaseBackend, ClipboardMonitor, detect_backend, payload_hash  # noqa: E402

_app = QApplication.instance() or QApplication(sys.argv[:1])

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"fake-image-payload"


class FakeBackend(BaseBackend):
    name = "fake"
    poll_interval = 0.2

    def __init__(self):
        self.text = None
        self.image = None
        self.copied = []

    def read_clipboard(self):
        return self.text, self.image

    def copy_text(self, text):
        self.copied.append(("text", text))
        return True

    def copy_image(self, png):
        self.copied.append(("image", png))
        return True


class Collector:
    def __init__(self):
        self.events = []
        self.event = threading.Event()
        self.lock = threading.Lock()

    def __call__(self, kind, payload):
        with self.lock:
            self.events.append((kind, payload))
            self.event.set()


class ClipboardMonitorTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.monitor = ClipboardMonitor(self.backend)
        self.collector = Collector()
        self.monitor.captured.connect(self.collector)
        self.addCleanup(self.monitor.stop)

    def _wait(self, timeout=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            _app.processEvents()
            with self.collector.lock:
                if self.collector.events:
                    self.collector.event.clear()
                    return True
            time.sleep(0.01)
        return False

    def test_seeds_existing_clipboard_without_capture(self):
        self.backend.text = "already there"
        self.monitor.start()
        for _ in range(6):
            _app.processEvents()
            time.sleep(0.1)
        self.assertEqual(self.collector.events, [])
        self.backend.text = "new value"
        self.assertTrue(self._wait())
        self.assertEqual(self.collector.events[-1], ("text", "new value"))

    def test_ignores_duplicates(self):
        self.monitor.start()
        self.backend.text = "one"
        self.assertTrue(self._wait())
        self.backend.text = "two"
        self.assertTrue(self._wait())
        self.backend.text = "two"
        for _ in range(5):
            _app.processEvents()
            time.sleep(0.1)
        self.assertEqual(self.collector.events, [("text", "one"), ("text", "two")])

    def test_captures_image(self):
        self.monitor.start()
        self.backend.image = PNG_BYTES
        self.assertTrue(self._wait())
        self.assertEqual(self.collector.events[-1], ("image", PNG_BYTES))

    def test_suppress_self_copy(self):
        self.monitor.start()
        self.monitor.suppress("text", "copied by us")
        self.backend.text = "copied by us"
        for _ in range(5):
            _app.processEvents()
            time.sleep(0.1)
        self.assertEqual(self.collector.events, [])
        self.backend.text = "typed by user"
        self.assertTrue(self._wait())
        self.assertEqual(self.collector.events[-1], ("text", "typed by user"))

    def test_trigger_forces_immediate_poll(self):
        self.monitor.start()
        _app.processEvents()
        time.sleep(0.15)
        self.backend.text = "instant"
        self.monitor.trigger()
        self.assertTrue(self._wait(0.3))
        self.assertEqual(self.collector.events[-1], ("text", "instant"))

    def test_resync_recaptures_current_clipboard(self):
        self.backend.text = "seeded"
        self.monitor.start()
        for _ in range(3):
            _app.processEvents()
            time.sleep(0.1)
        self.monitor.resync()
        self.assertTrue(self._wait())
        self.assertEqual(self.collector.events[-1], ("text", "seeded"))

    def test_stop_ends_thread(self):
        self.monitor.start()
        _app.processEvents()
        time.sleep(0.15)
        self.monitor.stop()
        self.assertTrue(all(not t.is_alive() for t in threading.enumerate() if t.name == "liderclip-clipboard"))

    def test_payload_hash_differs_by_kind(self):
        self.assertNotEqual(payload_hash("text", "abc"), payload_hash("image", "abc"))
        self.assertEqual(payload_hash("text", "abc"), payload_hash("text", "abc"))

    def test_detect_backend_returns_object(self):
        backend = detect_backend()
        self.assertTrue(hasattr(backend, "read_clipboard"))
        self.assertTrue(hasattr(backend, "copy_text"))


if __name__ == "__main__":
    unittest.main()
