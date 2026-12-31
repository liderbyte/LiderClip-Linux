"""Global keyboard shortcuts.

On X11 LiderClip grabs the shortcut keys directly through libX11 (ctypes), so
no extra tools or background daemons are needed. On Wayland the compositor
owns global shortcuts: bind ``liderclip --toggle`` in the desktop settings.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import select
import threading
from typing import Callable

# X11 constants
_CONTROL_MASK = 1 << 2
_SHIFT_MASK = 1 << 0
_MOD1_MASK = 1 << 3  # Alt
_MOD4_MASK = 1 << 6  # Super
_LOCK_MASK = 1 << 1
_MOD2_MASK = 1 << 4
_KEY_PRESS = 2
_GRAB_MODE_ASYNC = 1
_BAD_ACCESS = 10

_MOD_NAMES = {
    "ctrl": _CONTROL_MASK,
    "control": _CONTROL_MASK,
    "shift": _SHIFT_MASK,
    "alt": _MOD1_MASK,
    "mod1": _MOD1_MASK,
    "super": _MOD4_MASK,
    "meta": _MOD4_MASK,
    "win": _MOD4_MASK,
    "mod4": _MOD4_MASK,
}


def parse_shortcut(sequence: str) -> tuple[str, int] | None:
    """Parse a Qt-style shortcut such as ``Ctrl+Shift+V``.

    Returns ``(keysym_name, modifier_mask)`` or ``None`` if it cannot be used
    as a global X11 shortcut.
    """
    if not sequence or not isinstance(sequence, str):
        return None
    parts = [p.strip() for p in sequence.split("+") if p.strip()]
    if not parts:
        return None
    key = parts[-1]
    mask = 0
    for part in parts[:-1]:
        mod = _MOD_NAMES.get(part.lower())
        if mod is None:
            return None
        mask |= mod
    if key in ("+", "-"):
        return None
    if len(key) == 1:
        keysym = key.lower() if key.isalpha() else key
    else:
        keysym = key
    if mask == 0:
        # A bare key grab would block typing everywhere; require a modifier.
        return None
    return keysym, mask


class X11HotkeyListener(threading.Thread):
    """Listens for grabbed global hotkeys on X11."""

    def __init__(
        self,
        shortcuts: dict[str, str],
        on_activate: Callable[[str], None],
        on_failed: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(name="liderclip-hotkeys", daemon=True)
        self._shortcuts = {k: v for k, v in shortcuts.items() if k == "toggle"}
        self._on_activate = on_activate
        self._on_failed = on_failed
        self._stop_event = threading.Event()
        self._display = None
        self._xlib = None
        self.failed_actions: list[str] = []
        self._last_error = 0
        self._error_handler = None
        self.available = False
        # Map (masked state, keycode) -> action
        self._bindings: dict[tuple[int, int], str] = {}
        self._mask_bits = _CONTROL_MASK | _SHIFT_MASK | _MOD1_MASK | _MOD4_MASK

    # ------------------------------------------------------------------ ctypes
    def _load(self) -> bool:
        name = ctypes.util.find_library("X11") or "libX11.so.6"
        try:
            xlib = ctypes.CDLL(name)
        except OSError:
            return False
        xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        xlib.XOpenDisplay.restype = ctypes.c_void_p
        xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        xlib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        xlib.XDefaultRootWindow.restype = ctypes.c_ulong
        xlib.XStringToKeysym.argtypes = [ctypes.c_char_p]
        xlib.XStringToKeysym.restype = ctypes.c_ulong
        xlib.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        xlib.XKeysymToKeycode.restype = ctypes.c_ubyte
        xlib.XGrabKey.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
        ]
        xlib.XUngrabKey.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_ulong,
        ]
        xlib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        xlib.XFlush.argtypes = [ctypes.c_void_p]
        xlib.XPending.argtypes = [ctypes.c_void_p]
        xlib.XPending.restype = ctypes.c_int
        xlib.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        xlib.XConnectionNumber.argtypes = [ctypes.c_void_p]
        xlib.XConnectionNumber.restype = ctypes.c_int
        xlib.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        self._xlib = xlib
        return True

    def _install_error_handler(self) -> None:
        handler_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
        listener = self

        def handler(_display, event_ptr):  # type: ignore[no-untyped-def]
            try:
                address = event_ptr.value if hasattr(event_ptr, "value") else int(event_ptr)
                # XErrorEvent: type(4) pad(4) display(8) resourceid(8) serial(8) error_code(1)
                code = ctypes.c_ubyte.from_address(address + 32).value
                listener._last_error = int(code)
            except Exception:
                listener._last_error = -1
            return 0

        self._error_handler = handler_type(handler)  # keep a reference alive
        self._xlib.XSetErrorHandler(ctypes.cast(self._error_handler, ctypes.c_void_p))

    # ------------------------------------------------------------------ thread
    def run(self) -> None:
        if not self._load():
            return
        xlib = self._xlib
        display = xlib.XOpenDisplay(None)
        if not display:
            for action in self._shortcuts:
                self._fail(action)
            return
        self._display = display
        try:
            self._install_error_handler()
            root = xlib.XDefaultRootWindow(display)
            lock_variants = (_LOCK_MASK, _MOD2_MASK, _LOCK_MASK | _MOD2_MASK)
            for action, sequence in self._shortcuts.items():
                parsed = parse_shortcut(sequence)
                if parsed is None:
                    self._fail(action)
                    continue
                keysym_name, mask = parsed
                keysym = xlib.XStringToKeysym(keysym_name.encode("utf-8"))
                keycode = xlib.XKeysymToKeycode(display, keysym) if keysym else 0
                if not keycode:
                    self._fail(action)
                    continue
                xlib.XSync(display, 0)
                self._last_error = 0
                for extra in (0, *lock_variants):
                    xlib.XGrabKey(
                        display,
                        int(keycode),
                        int(mask | extra),
                        root,
                        1,
                        _GRAB_MODE_ASYNC,
                        _GRAB_MODE_ASYNC,
                    )
                xlib.XSync(display, 0)
                if self._last_error == _BAD_ACCESS:
                    self._fail(action)
                    for extra in (0, *lock_variants):
                        xlib.XUngrabKey(display, int(keycode), int(mask | extra), root)
                    xlib.XSync(display, 0)
                else:
                    self._bindings[(mask, int(keycode))] = action
            self.available = bool(self._bindings)
            xlib.XFlush(display)

            event_buffer = (ctypes.c_long * 24)()
            event_ptr = ctypes.cast(event_buffer, ctypes.c_void_p)
            fd = xlib.XConnectionNumber(display)
            while not self._stop_event.is_set():
                try:
                    readable, _, _ = select.select([fd], [], [], 0.35)
                except (OSError, ValueError):
                    break
                if not readable:
                    continue
                while xlib.XPending(display) > 0:
                    xlib.XNextEvent(display, event_ptr)
                    event_type = ctypes.c_int.from_buffer(event_buffer).value
                    if event_type == _KEY_PRESS:
                        # XKeyEvent: state at offset 80, keycode at offset 84
                        address = event_ptr.value if hasattr(event_ptr, "value") else int(event_ptr)
                        state = ctypes.c_uint.from_address(address + 80).value
                        keycode = ctypes.c_uint.from_address(address + 84).value
                        masked = state & self._mask_bits
                        action = self._bindings.get((masked, int(keycode)))
                        if action:
                            self._on_activate(action)
        finally:
            try:
                xlib.XCloseDisplay(display)
            except Exception:
                pass
            self._display = None

    def _fail(self, action: str) -> None:
        self.failed_actions.append(action)
        if self._on_failed is not None:
            try:
                self._on_failed(action)
            except Exception:
                pass

    def stop(self) -> None:
        self._stop_event.set()
        if self.is_alive():
            self.join(timeout=1.5)


class HotkeyManager:
    """Owns the platform hotkey listener."""

    def __init__(
        self,
        on_activate: Callable[[str], None],
        on_failed: Callable[[str], None] | None = None,
    ) -> None:
        self._on_activate = on_activate
        self._on_failed = on_failed
        self._listener: X11HotkeyListener | None = None
        self.failed: set[str] = set()
        self.mode = "off"

    def apply(self, shortcuts: dict[str, str]) -> str:
        """(Re)register global shortcuts. Returns the active mode."""
        self.stop()
        from services.desktop import is_wayland

        if not is_wayland():
            listener = X11HotkeyListener(shortcuts, self._on_activate, self._on_failed)
            listener.start()
            self._listener = listener
            self.mode = "x11"
            return self.mode
        self.mode = "wayland"
        return self.mode

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
