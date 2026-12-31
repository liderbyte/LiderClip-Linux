"""Small helpers for desktop session information."""

from __future__ import annotations

import os
import shutil
import subprocess


def is_wayland() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) or (
        os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
    )


def is_x11() -> bool:
    return bool(os.environ.get("DISPLAY")) and not is_wayland()


def active_window_class() -> str:
    """Class (WM_CLASS or app id) of the focused window, lower-cased.

    Returns an empty string when it cannot be determined.
    """
    if not os.environ.get("DISPLAY"):
        return ""
    xdotool = shutil.which("xdotool")
    if xdotool:
        try:
            result = subprocess.run(
                [xdotool, "getactivewindow", "getwindowclassname"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=0.4,
                check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.decode("utf-8", "replace").strip().lower()
        except (OSError, subprocess.SubprocessError):
            pass
    xprop = shutil.which("xprop")
    if xprop:
        try:
            result = subprocess.run(
                [xprop, "-root", "_NET_ACTIVE_WINDOW"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=0.4,
                check=False,
            )
            if result.returncode == 0:
                ids = result.stdout.decode("utf-8", "replace").split("#")[-1].split(",")
                window_id = ids[0].strip() if ids else ""
                if window_id and window_id != "0x0":
                    prop = subprocess.run(
                        [xprop, "-id", window_id, "WM_CLASS"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        timeout=0.4,
                        check=False,
                    )
                    if prop.returncode == 0:
                        text = prop.stdout.decode("utf-8", "replace")
                        if "=" in text:
                            values = [v.strip().strip('"') for v in text.split("=", 1)[1].split(",")]
                            if values:
                                return values[-1].lower()
        except (OSError, subprocess.SubprocessError):
            pass
    return ""


def app_matches_excluded(window_class: str, excluded: list[str]) -> bool:
    """True when the window class matches an excluded application entry."""
    if not window_class:
        return False
    name = window_class.strip().lower()
    for entry in excluded:
        entry = entry.strip().lower()
        if not entry:
            continue
        if name == entry or entry in name:
            return True
    return False
