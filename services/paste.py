"""Paste into the previously active application.

The clipboard text is put on the system clipboard first (with the monitor
suppression mechanism). Then LiderClip hides, waits a short delay so the
window manager can return focus, and sends Ctrl+V through a local input
injection tool. Nothing in this module uses the network or a shell, and it
never logs clipboard content.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass

from services.desktop import is_wayland

logger = logging.getLogger("liderclip.paste")

# Short delay between hiding LiderClip and sending Ctrl+V, so the window
# manager / compositor can give focus back to the previous application.
PASTE_DELAY_MS = 180

# Shown whenever automatic Ctrl+V is not available or did not work.
FALLBACK_MESSAGE = "Copied — press Ctrl+V to paste manually."

# Desktops that block synthetic keyboard input on Wayland (wlroots-style
# virtual keyboard tools such as wtype and dotool do not work there).
_BLOCKING_DESKTOPS = {"gnome", "kde"}
_GNOME_MARKERS = ("gnome", "unity", "cinnamon", "mate", "budgie", "pantheon")
_KDE_MARKERS = ("kde", "plasma")
_WLROOTS_NAMES = {"river", "wayfire", "labwc", "dwl", "qtile", "sway", "hyprland"}

_YDOTOOL_SOCKETS = ("/run/ydotoold.sock", "/tmp/.ydotool_socket")

_SESSION_LABELS = {
    "sway": "Wayland (Sway)",
    "hyprland": "Wayland (Hyprland)",
    "wlroots": "Wayland (wlroots-based)",
    "gnome": "Wayland (GNOME)",
    "kde": "Wayland (KDE Plasma)",
    "wayland-other": "Wayland (other compositor)",
    "x11": "X11",
    "unknown": "Unknown session",
}


@dataclass(frozen=True)
class SessionInfo:
    """Detected display session and desktop family."""

    session_type: str  # "wayland", "x11" or "unknown"
    desktop: str  # "gnome", "kde", "sway", "hyprland", "wlroots", "wayland-other", "x11", "unknown"
    desktop_names: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        if self.session_type == "x11":
            raw = [name.upper() for name in self.desktop_names if name not in ("x11", "default")]
            return f"X11 ({raw[0]})" if raw else "X11"
        return _SESSION_LABELS.get(self.desktop, "Wayland")


@dataclass(frozen=True)
class PasteStatus:
    """Result of paste backend detection, used by the UI and the notice."""

    backend: str | None
    session: SessionInfo
    detail: str = ""
    missing: tuple[str, ...] = ()
    hint: str = ""

    @property
    def available(self) -> bool:
        return self.backend is not None

    @property
    def session_label(self) -> str:
        return self.session.label


def _desktop_names() -> set[str]:
    raw = ":".join(
        (
            os.environ.get("XDG_CURRENT_DESKTOP", ""),
            os.environ.get("XDG_SESSION_DESKTOP", ""),
            os.environ.get("DESKTOP_SESSION", ""),
        )
    )
    return {part.strip().lower() for part in raw.split(":") if part.strip()}


def _has_marker(names: set[str], markers: tuple[str, ...]) -> bool:
    return any(marker in name for name in names for marker in markers)


def detect_session() -> SessionInfo:
    """Detect the session type and desktop family from the environment."""
    names = _desktop_names()
    if is_wayland():
        if _has_marker(names, ("hyprland",)) or os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            desktop = "hyprland"
        elif _has_marker(names, ("sway",)) or os.environ.get("SWAYSOCK"):
            desktop = "sway"
        elif _has_marker(names, _KDE_MARKERS):
            desktop = "kde"
        elif _has_marker(names, _GNOME_MARKERS):
            desktop = "gnome"
        elif names & _WLROOTS_NAMES:
            desktop = "wlroots"
        else:
            desktop = "wayland-other"
        return SessionInfo("wayland", desktop, tuple(sorted(names)))
    if os.environ.get("DISPLAY"):
        return SessionInfo("x11", "x11", tuple(sorted(names)))
    return SessionInfo("unknown", "unknown", tuple(sorted(names)))


def _ydotool_socket_ready() -> bool:
    """True when the ydotool daemon socket exists and is writable."""
    custom = os.environ.get("YDOTOOL_SOCKET")
    candidates = (custom,) if custom else _YDOTOOL_SOCKETS
    for path in candidates:
        if path and os.path.exists(path) and os.access(path, os.W_OK):
            return True
    return False


def _ydotool_available() -> bool:
    return bool(shutil.which("ydotool")) and _ydotool_socket_ready()


def _wayland_candidates(desktop: str) -> tuple[str, ...]:
    """Input tools to try for a Wayland desktop, in order of preference."""
    if desktop == "kde":
        # KDE blocks wtype/dotool. kdotool uses KWin scripting; ydotool uses uinput.
        return ("kdotool", "ydotool")
    if desktop == "gnome":
        # GNOME blocks wtype/dotool. Only a kernel-level tool can work.
        return ("ydotool",)
    if desktop in ("sway", "hyprland", "wlroots"):
        return ("wtype", "dotool", "ydotool")
    # Unknown Wayland compositor: try virtual-keyboard tools, but never assume success.
    return ("wtype", "dotool", "ydotool")


def _find_tool(candidates: tuple[str, ...]) -> str | None:
    for tool in candidates:
        if tool == "ydotool":
            if _ydotool_available():
                return tool
        elif shutil.which(tool):
            return tool
    return None


def describe_paste_status() -> PasteStatus:
    """Detect the session and pick the best usable paste backend."""
    session = detect_session()
    if session.session_type == "unknown":
        return PasteStatus(
            backend=None,
            session=session,
            detail="No graphical session was detected.",
            missing=(),
            hint="Start LiderClip inside a graphical desktop session.",
        )
    if session.session_type == "x11":
        if shutil.which("xdotool"):
            return PasteStatus(backend="xdotool", session=session)
        return PasteStatus(
            backend=None,
            session=session,
            detail="xdotool is not installed.",
            missing=("xdotool",),
            hint="Install xdotool with your package manager, then reopen LiderClip to enable automatic paste.",
        )

    desktop = session.desktop
    tool = _find_tool(_wayland_candidates(desktop))
    if tool is not None:
        return PasteStatus(backend=tool, session=session)

    missing: list[str] = []
    if desktop == "kde":
        if not shutil.which("kdotool"):
            missing.append("kdotool")
        if not shutil.which("ydotool"):
            missing.append("ydotool")
        elif not _ydotool_socket_ready():
            missing.append("ydotool daemon")
        return PasteStatus(
            backend=None,
            session=session,
            detail="KDE Plasma Wayland blocks wtype and dotool, and no usable tool was found.",
            missing=tuple(missing),
            hint=(
                "Install kdotool (KWin scripting) or set up ydotool with its daemon and uinput access. "
                "LiderClip never asks for root or changes permissions."
            ),
        )
    if desktop == "gnome":
        if not shutil.which("ydotool"):
            missing.append("ydotool")
        elif not _ydotool_socket_ready():
            missing.append("ydotool daemon")
        return PasteStatus(
            backend=None,
            session=session,
            detail="GNOME Wayland blocks automatic paste tools by default.",
            missing=tuple(missing),
            hint=(
                "GNOME blocks wtype and dotool. To enable automatic paste, install ydotool and start "
                "ydotoold with uinput access for your user. Otherwise use Ctrl+V manually."
            ),
        )
    missing.append("wtype")
    if not shutil.which("dotool"):
        missing.append("dotool")
    if not shutil.which("ydotool"):
        missing.append("ydotool")
    elif not _ydotool_socket_ready():
        missing.append("ydotool daemon")
    return PasteStatus(
        backend=None,
        session=session,
        detail="No Wayland paste tool is installed.",
        missing=tuple(missing),
        hint=(
            "Install wtype (recommended for wlroots-based compositors) or dotool. "
            "LiderClip never asks for root or changes permissions."
        ),
    )


def detect_injector() -> str | None:
    """Pick an installed input injection tool for this session, if any.

    Returns the tool name ("xdotool", "wtype", "dotool", "ydotool" or
    "kdotool") or None when automatic Ctrl+V is not available.
    """
    status = describe_paste_status()
    if status.backend is None:
        logger.info(
            "paste backend unavailable: session=%s desktop=%s detail=%s",
            status.session.session_type,
            status.session.desktop,
            status.detail,
        )
    else:
        logger.info(
            "paste backend selected: %s session=%s desktop=%s",
            status.backend,
            status.session.session_type,
            status.session.desktop,
        )
    return status.backend


def fallback_message(status: PasteStatus | None = None) -> str:
    """Truthful message for the manual-paste fallback."""
    detail = status.detail if status is not None and status.detail else ""
    if detail:
        return f"{FALLBACK_MESSAGE} {detail}"
    return FALLBACK_MESSAGE


def _active_window_id() -> str:
    """X11 window id of the focused window, or an empty string."""
    if is_wayland() or not os.environ.get("DISPLAY"):
        return ""
    xdotool = shutil.which("xdotool")
    if not xdotool:
        return ""
    try:
        result = subprocess.run(
            [xdotool, "getactivewindow"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=0.4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    return result.stdout.decode("utf-8", "replace").strip()


def remember_active_window() -> str:
    """Remember the active X11 window before LiderClip takes focus.

    Wayland does not allow normal applications to query the focused window,
    so this returns an empty string there. The compositor returns focus to the
    previous application when LiderClip hides.
    """
    return _active_window_id()


def _run(args: list[str], timeout: float, input_bytes: bytes | None = None) -> bool:
    try:
        result = subprocess.run(
            args,
            input=input_bytes,
            stdin=subprocess.DEVNULL if input_bytes is None else None,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def inject_paste(tool: str, target_window: str = "") -> bool:
    """Send Ctrl+V with the given tool. Returns True only when the tool
    reported success. Runs blocking subprocesses; call it off the GUI thread.
    """
    if tool == "xdotool":
        exe = shutil.which("xdotool")
        if not exe:
            return False
        if target_window:
            if not _run(
                [exe, "windowactivate", "--sync", target_window], timeout=0.6
            ):
                # Focus could not be returned: do not paste into the wrong app.
                logger.info("paste aborted: could not activate target window")
                return False
            active = _active_window_id()
            if active and active != target_window:
                logger.info("paste aborted: active window changed")
                return False
        ok = _run([exe, "key", "--clearmodifiers", "ctrl+v"], timeout=1.0)
        if not ok:
            logger.warning("paste failed: xdotool returned an error")
        return ok
    if tool == "kdotool":
        exe = shutil.which("kdotool")
        if not exe:
            return False
        ok = _run([exe, "key", "ctrl+v"], timeout=1.0)
        if not ok:
            logger.warning("paste failed: kdotool returned an error")
        return ok
    if tool == "wtype":
        exe = shutil.which("wtype")
        if not exe:
            return False
        ok = _run([exe, "-M", "ctrl", "-k", "v", "-m", "ctrl"], timeout=1.0)
        if not ok:
            logger.warning("paste failed: wtype returned an error")
        return ok
    if tool == "dotool":
        exe = shutil.which("dotool")
        if not exe:
            return False
        ok = _run([exe], timeout=1.0, input_bytes=b"key ctrl+v\n")
        if not ok:
            logger.warning("paste failed: dotool returned an error")
        return ok
    if tool == "ydotool":
        exe = shutil.which("ydotool")
        if not exe:
            return False
        # Linux keycodes: LEFTCTRL=29, V=47.
        ok = _run(
            [exe, "key", "29:1", "47:1", "47:0", "29:0"], timeout=1.0
        )
        if not ok:
            logger.warning("paste failed: ydotool returned an error")
        return ok
    return False
