"""Paste into the previously active application.

The clipboard text is put on the system clipboard first (with the monitor
suppression mechanism). Then LiderClip hides, waits a short delay so the
window manager can return focus, and sends Ctrl+V through a local input
injection tool. Nothing in this module uses the network or a shell.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from services.desktop import is_wayland

# Short delay between hiding LiderClip and sending Ctrl+V, so the window
# manager can give focus back to the previous application.
PASTE_DELAY_MS = 180

_GNOME_KDE_MARKERS = ("gnome", "kde", "plasma", "unity", "cinnamon", "mate", "budgie")


def _desktop_names() -> set[str]:
    raw = ":".join(
        (
            os.environ.get("XDG_CURRENT_DESKTOP", ""),
            os.environ.get("XDG_SESSION_DESKTOP", ""),
            os.environ.get("DESKTOP_SESSION", ""),
        )
    )
    return {part.strip().lower() for part in raw.split(":") if part.strip()}


def _blocks_injection() -> bool:
    """GNOME and KDE (and similar) block synthetic input tools by default."""
    return any(
        marker in name for name in _desktop_names() for marker in _GNOME_KDE_MARKERS
    )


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
    """Remember the active X11 window before LiderClip takes focus."""
    return _active_window_id()


def detect_injector() -> str | None:
    """Pick an installed input injection tool for this session, if any.

    Returns the tool name ("xdotool", "wtype", "dotool" or "ydotool") or
    None when automatic Ctrl+V is not available.
    """
    if is_wayland():
        if _blocks_injection():
            # wtype uses the virtual keyboard protocol, which GNOME and KDE
            # block by default. Never claim automatic paste there.
            return None
        if shutil.which("wtype"):
            return "wtype"
        if shutil.which("dotool"):
            return "dotool"
        if shutil.which("ydotool"):
            return "ydotool"
        return None
    if shutil.which("xdotool"):
        return "xdotool"
    return None


def inject_paste(tool: str, target_window: str = "") -> bool:
    """Send Ctrl+V with the given tool. Returns True only when the tool
    reported success. Runs blocking subprocesses; call it off the GUI thread.
    """
    try:
        if tool == "xdotool":
            exe = shutil.which("xdotool")
            if not exe:
                return False
            if target_window:
                try:
                    subprocess.run(
                        [exe, "windowactivate", "--sync", target_window],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=0.6,
                        check=False,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass
            result = subprocess.run(
                [exe, "key", "--clearmodifiers", "ctrl+v"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=False,
            )
            return result.returncode == 0
        if tool == "wtype":
            exe = shutil.which("wtype")
            if not exe:
                return False
            result = subprocess.run(
                [exe, "-M", "ctrl", "-k", "v", "-m", "ctrl"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=False,
            )
            return result.returncode == 0
        if tool == "dotool":
            exe = shutil.which("dotool")
            if not exe:
                return False
            result = subprocess.run(
                [exe],
                input=b"key ctrl+v\n",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=False,
            )
            return result.returncode == 0
        if tool == "ydotool":
            exe = shutil.which("ydotool")
            if not exe:
                return False
            # Linux keycodes: LEFTCTRL=29, V=47.
            result = subprocess.run(
                [exe, "key", "29:1", "47:1", "47:0", "29:0"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=False,
            )
            return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
    return False
