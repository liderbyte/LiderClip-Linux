"""Configuration management for LiderClip.

Settings are stored locally as JSON in ``~/.config/liderclip/settings.json``.
Nothing in this module ever touches the network.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

APP_NAME = "LiderClip"
APP_VERSION = "1.0.0"
APP_ID = "liderclip"
TAGLINE = "Your Clipboard. Your Privacy."

DEFAULT_SHORTCUTS: dict[str, str] = {
    "toggle": "Ctrl+Shift+V",
    "search": "Ctrl+K",
    "copy": "Ctrl+C",
    "delete": "Delete",
    "close": "Escape",
}

SHORTCUT_LABELS: dict[str, str] = {
    "toggle": "Open clipboard manager (global)",
    "search": "Focus search",
    "copy": "Copy selected item",
    "delete": "Delete selected item",
    "close": "Close window",
}

THEMES = ("dark", "amoled", "light")


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / APP_ID


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return Path(base) / APP_ID


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(base) / APP_ID


def settings_path() -> Path:
    return config_dir() / "settings.json"


class Settings:
    """Small, typed settings object backed by a JSON file."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else settings_path()
        # General
        self.max_items: int = 500
        self.autostart: bool = False
        self.start_minimized: bool = False
        self.theme: str = "amoled"
        # History cleanup
        self.auto_clear_days: int = 0  # 0 = never
        self.clear_on_exit: bool = False
        # Privacy / capture
        self.excluded_apps: list[str] = []
        self.save_images: bool = True
        self.show_timestamps: bool = True
        # Shortcuts
        self.shortcuts: dict[str, str] = dict(DEFAULT_SHORTCUTS)
        self.load()

    # ------------------------------------------------------------------ load
    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(raw, dict):
            return
        self.max_items = _as_int(raw.get("max_items"), self.max_items, 10, 100_000)
        self.autostart = _as_bool(raw.get("autostart"), self.autostart)
        self.start_minimized = _as_bool(raw.get("start_minimized"), self.start_minimized)
        theme = raw.get("theme")
        if isinstance(theme, str) and theme in THEMES:
            self.theme = theme
        self.auto_clear_days = _as_int(raw.get("auto_clear_days"), self.auto_clear_days, 0, 3650)
        self.clear_on_exit = _as_bool(raw.get("clear_on_exit"), self.clear_on_exit)
        self.save_images = _as_bool(raw.get("save_images"), self.save_images)
        self.show_timestamps = _as_bool(raw.get("show_timestamps"), self.show_timestamps)
        excluded = raw.get("excluded_apps")
        if isinstance(excluded, list):
            self.excluded_apps = [str(a).strip().lower() for a in excluded if str(a).strip()]
        shortcuts = raw.get("shortcuts")
        if isinstance(shortcuts, dict):
            merged = dict(DEFAULT_SHORTCUTS)
            for key in DEFAULT_SHORTCUTS:
                value = shortcuts.get(key)
                if isinstance(value, str):
                    merged[key] = value
            self.shortcuts = merged

    # ------------------------------------------------------------------ save
    def save(self) -> None:
        data: dict[str, Any] = {
            "max_items": self.max_items,
            "autostart": self.autostart,
            "start_minimized": self.start_minimized,
            "theme": self.theme,
            "auto_clear_days": self.auto_clear_days,
            "clear_on_exit": self.clear_on_exit,
            "save_images": self.save_images,
            "show_timestamps": self.show_timestamps,
            "excluded_apps": list(self.excluded_apps),
            "shortcuts": dict(self.shortcuts),
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".settings-", dir=str(self.path.parent))
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        except OSError:
            # A read-only or broken config location must never crash the app.
            pass

    # -------------------------------------------------------------- helpers
    def normalized_excluded(self) -> list[str]:
        seen: list[str] = []
        for entry in self.excluded_apps:
            item = entry.strip().lower()
            if item and item not in seen:
                seen.append(item)
        return seen

    def shortcut(self, action: str) -> str:
        return self.shortcuts.get(action, DEFAULT_SHORTCUTS.get(action, ""))


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return default
