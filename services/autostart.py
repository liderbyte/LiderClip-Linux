"""XDG autostart integration (launch LiderClip on login)."""

from __future__ import annotations

import shlex
import shutil
import sys
from pathlib import Path

from settings.settings import APP_NAME, TAGLINE, config_dir

DESKTOP_FILE_NAME = "liderclip.desktop"


def launch_command() -> list[str]:
    """Command that starts this installation of LiderClip."""
    installed = shutil.which("liderclip")
    if installed:
        return [installed]
    local = Path.home() / ".local" / "bin" / "liderclip"
    if local.exists():
        return [str(local)]
    main = Path(__file__).resolve().parent.parent / "main.py"
    if main.exists():
        return [sys.executable, str(main)]
    return [sys.executable, "-m", "liderclip"]


def autostart_dir() -> Path:
    base = config_dir().parent  # ~/.config
    return base / "autostart"


def autostart_file() -> Path:
    return autostart_dir() / DESKTOP_FILE_NAME


def is_autostart_enabled() -> bool:
    return autostart_file().exists()


def set_autostart(enabled: bool) -> bool:
    path = autostart_file()
    if not enabled:
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError:
            return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        exec_line = shlex.join(launch_command())
        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            f"Comment={TAGLINE}\n"
            f"Exec={exec_line}\n"
            "Icon=liderclip\n"
            "Terminal=false\n"
            "Hidden=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        path.write_text(content, encoding="utf-8")
        return True
    except OSError:
        return False
