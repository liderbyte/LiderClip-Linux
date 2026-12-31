"""Clipboard backends and asynchronous clipboard monitor.

The monitor never runs clipboard reads on the GUI thread (except for the
Qt-only fallback backend used when no command line clipboard tool exists).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, Signal


class BaseBackend:
    """Interface for a clipboard implementation."""

    name = "base"
    supports_images = True
    uses_qt = False
    poll_interval = 0.5

    def read_clipboard(self) -> tuple[str | None, bytes | None]:
        raise NotImplementedError

    def copy_text(self, text: str) -> bool:
        raise NotImplementedError

    def copy_image(self, png: bytes) -> bool:
        return False


def _run(args: list[str], timeout: float = 0.8) -> subprocess.CompletedProcess[bytes] | None:
    try:
        return subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


class X11Backend(BaseBackend):
    """Clipboard access for X11 through xclip or xsel."""

    name = "x11"

    def __init__(self) -> None:
        self.xclip = shutil.which("xclip")
        self.xsel = shutil.which("xsel") if not self.xclip else None
        self.supports_images = bool(self.xclip)
        self.poll_interval = 1.2  # Qt's dataChanged signal wakes us faster

    def read_clipboard(self) -> tuple[str | None, bytes | None]:
        if self.xclip:
            return self._read_xclip()
        if self.xsel:
            result = _run([self.xsel, "-b", "-o"])
            if result and result.returncode == 0 and result.stdout:
                return result.stdout.decode("utf-8", "replace"), None
        return None, None

    def _read_xclip(self) -> tuple[str | None, bytes | None]:
        assert self.xclip
        result = _run([self.xclip, "-o", "-selection", "clipboard"])
        if result and result.returncode == 0 and result.stdout:
            text = result.stdout.decode("utf-8", "replace").replace("\x00", "")
            if text:
                return text, None
        targets = _run([self.xclip, "-o", "-selection", "clipboard", "-t", "TARGETS"])
        if targets and targets.returncode == 0 and b"image/png" in targets.stdout:
            image = _run(
                [self.xclip, "-o", "-selection", "clipboard", "-t", "image/png"], timeout=1.5
            )
            if image and image.returncode == 0 and image.stdout.startswith(b"\x89PNG"):
                return None, image.stdout
        return None, None

    def copy_text(self, text: str) -> bool:
        data = text.encode("utf-8")
        if self.xclip:
            return _spawn_with_input([self.xclip, "-selection", "clipboard", "-i"], data)
        if self.xsel:
            return _spawn_with_input([self.xsel, "-b", "-i"], data)
        return False

    def copy_image(self, png: bytes) -> bool:
        if not self.xclip:
            return False
        path = _image_temp_path()
        try:
            path.write_bytes(png)
        except OSError:
            return False
        try:
            proc = subprocess.Popen(
                [self.xclip, "-selection", "clipboard", "-t", "image/png", "-i", str(path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            proc.wait(timeout=1.0)
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


class WaylandBackend(BaseBackend):
    """Clipboard access for Wayland through wl-copy / wl-paste."""

    name = "wayland"

    def __init__(self) -> None:
        self.wl_copy = shutil.which("wl-copy")
        self.wl_paste = shutil.which("wl-paste")
        self.supports_images = bool(self.wl_copy and self.wl_paste)
        self.poll_interval = 0.45

    def read_clipboard(self) -> tuple[str | None, bytes | None]:
        if not self.wl_paste:
            return None, None
        result = _run([self.wl_paste, "--no-newline", "--type", "text"], timeout=1.0)
        if result and result.returncode == 0 and result.stdout:
            text = result.stdout.decode("utf-8", "replace").replace("\x00", "")
            if text:
                return text, None
        types = _run([self.wl_paste, "--list-types"], timeout=1.0)
        if types and types.returncode == 0 and b"image/png" in types.stdout:
            image = _run([self.wl_paste, "--no-newline", "--type", "image/png"], timeout=1.5)
            if image and image.returncode == 0 and image.stdout.startswith(b"\x89PNG"):
                return None, image.stdout
        return None, None

    def copy_text(self, text: str) -> bool:
        if not self.wl_copy:
            return False
        return _spawn_with_input([self.wl_copy], text.encode("utf-8"))

    def copy_image(self, png: bytes) -> bool:
        if not self.wl_copy:
            return False
        return _spawn_with_input([self.wl_copy, "--type", "image/png"], png)


class QtBackend(BaseBackend):
    """Fallback that uses Qt's own clipboard (runs on the GUI thread)."""

    name = "qt"
    uses_qt = True
    supports_images = True
    poll_interval = 0.4

    def _clipboard(self):
        from PySide6.QtGui import QGuiApplication

        return QGuiApplication.clipboard()

    def read_clipboard(self) -> tuple[str | None, bytes | None]:
        clipboard = self._clipboard()
        if clipboard is None:
            return None, None
        mime = clipboard.mimeData()
        if mime is None:
            return None, None
        if mime.hasText():
            text = clipboard.text()
            if text:
                return text, None
        if mime.hasImage():
            image = clipboard.image()
            if not image.isNull():
                data = QByteArray()
                buffer = QBuffer(data)
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                if image.save(buffer, "PNG"):
                    buffer.close()
                    return None, bytes(data)
        return None, None

    def copy_text(self, text: str) -> bool:
        clipboard = self._clipboard()
        if clipboard is None:
            return False
        clipboard.setText(text)
        return True

    def copy_image(self, png: bytes) -> bool:
        from PySide6.QtGui import QImage

        clipboard = self._clipboard()
        if clipboard is None:
            return False
        image = QImage.fromData(QByteArray(png), "PNG")
        if image.isNull():
            return False
        clipboard.setImage(image)
        return True


class NullBackend(BaseBackend):
    """Used when no clipboard mechanism exists at all."""

    name = "none"
    supports_images = False
    poll_interval = 1.0

    def __init__(self) -> None:
        self.error = "No clipboard tool found. Install xclip (X11) or wl-clipboard (Wayland)."

    def read_clipboard(self) -> tuple[str | None, bytes | None]:
        return None, None

    def copy_text(self, text: str) -> bool:
        return False

    def copy_image(self, png: bytes) -> bool:
        return False


def detect_backend() -> BaseBackend:
    """Pick the best clipboard backend for the current session."""
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or session == "wayland"
    x11 = bool(os.environ.get("DISPLAY"))
    if wayland and shutil.which("wl-copy") and shutil.which("wl-paste"):
        return WaylandBackend()
    if x11 and (shutil.which("xclip") or shutil.which("xsel")):
        return X11Backend()
    if wayland and x11 and shutil.which("xclip"):
        # XWayland session with xclip only.
        return X11Backend()
    if x11 or wayland:
        return QtBackend()
    return NullBackend()


def _image_temp_path() -> Path:
    from settings.settings import cache_dir

    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "clipboard-image.png"


def _spawn_with_input(args: list[str], data: bytes, timeout: float = 1.0) -> bool:
    """Feed a clipboard owner tool its data and wait for it to fork."""
    try:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    try:
        proc.communicate(data, timeout=timeout)
    except subprocess.TimeoutExpired:
        # The owner tool is serving the selection; leave it running.
        return True
    return proc.returncode == 0


MAX_TEXT_BYTES = 2_000_000
MAX_IMAGE_BYTES = 20_000_000


def payload_hash(kind: str, payload: str | bytes) -> str:
    hasher = hashlib.sha256()
    hasher.update(kind.encode("ascii"))
    hasher.update(b"\0")
    if isinstance(payload, bytes):
        hasher.update(payload)
    else:
        hasher.update(payload.encode("utf-8", "surrogatepass"))
    return hasher.hexdigest()


class ClipboardMonitor(QObject):
    """Watches the system clipboard and emits ``captured`` for new content.

    Signal arguments: ``(kind, payload)`` where kind is ``"text"`` or
    ``"image"`` and payload is ``str`` or PNG ``bytes``.
    """

    captured = Signal(str, object)

    def __init__(self, backend: BaseBackend, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._interval = max(0.2, float(backend.poll_interval))
        self._last_hash: str | None = None
        self._suppressed: set[str] = set()
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._timer: QTimer | None = None
        self._seeded = False

    # -------------------------------------------------------------- control
    def start(self) -> None:
        if self.backend.uses_qt:
            self._seed_sync()
            self._timer = QTimer(self)
            self._timer.setInterval(int(self._interval * 1000))
            self._timer.timeout.connect(self._poll_sync)
            self._timer.start()
            from PySide6.QtGui import QGuiApplication

            clipboard = QGuiApplication.clipboard()
            if clipboard is not None:
                clipboard.dataChanged.connect(self._poll_sync)
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._thread_main, name="liderclip-clipboard", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.5)

    def trigger(self) -> None:
        """Ask the worker to poll right now (event driven wake-up)."""
        self._wake.set()
        if self.backend.uses_qt:
            self._poll_sync()

    def suppress(self, kind: str, payload: str | bytes) -> None:
        """Ignore the next capture of this exact content (self-copy)."""
        digest = payload_hash(kind, payload)
        with self._lock:
            self._suppressed.add(digest)
            if len(self._suppressed) > 32:
                self._suppressed.pop()

    def resync(self) -> None:
        """Forget the last seen content and capture the clipboard again."""
        self._last_hash = None
        self.trigger()

    # --------------------------------------------------------------- worker
    def _thread_main(self) -> None:
        # Seed with the current clipboard so existing content is not saved at launch.
        try:
            text, image = self.backend.read_clipboard()
            self._last_hash = self._hash_of(text, image)
        except Exception:
            self._last_hash = None
        while not self._stop.is_set():
            self._wake.wait(self._interval)
            self._wake.clear()
            if self._stop.is_set():
                break
            self._poll_once()

    def _poll_once(self) -> None:
        if not self._seeded:
            self._seeded = True
        try:
            text, image = self.backend.read_clipboard()
        except Exception:
            return
        digest = self._hash_of(text, image)
        if digest is None or digest == self._last_hash:
            return
        self._last_hash = digest
        with self._lock:
            if digest in self._suppressed:
                self._suppressed.discard(digest)
                return
        if image is not None:
            if len(image) <= MAX_IMAGE_BYTES:
                self.captured.emit("image", image)
        elif text:
            if len(text.encode("utf-8", "ignore")) <= MAX_TEXT_BYTES:
                self.captured.emit("text", text)

    @staticmethod
    def _hash_of(text: str | None, image: bytes | None) -> str | None:
        if image:
            return payload_hash("image", image)
        if text:
            return payload_hash("text", text)
        return None

    # ------------------------------------------------- Qt fallback (GUI thread)
    def _seed_sync(self) -> None:
        try:
            text, image = self.backend.read_clipboard()
        except Exception:
            return
        self._last_hash = self._hash_of(text, image)

    def _poll_sync(self) -> None:
        self._poll_once()
