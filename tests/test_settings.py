import json
import os
import tempfile
import unittest
from pathlib import Path

from services.hotkeys import parse_shortcut
from settings.settings import DEFAULT_SHORTCUTS, Settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "settings.json"

    def test_defaults(self):
        s = Settings(self.path)
        self.assertEqual(s.max_items, 500)
        self.assertEqual(s.theme, "amoled")
        self.assertFalse(s.autostart)
        self.assertFalse(s.clear_on_exit)
        self.assertEqual(s.auto_clear_days, 0)
        self.assertEqual(s.shortcuts, DEFAULT_SHORTCUTS)
        self.assertEqual(s.excluded_apps, [])

    def test_save_and_load(self):
        s = Settings(self.path)
        s.max_items = 1200
        s.theme = "amoled"
        s.autostart = True
        s.start_minimized = True
        s.clear_on_exit = True
        s.auto_clear_days = 30
        s.excluded_apps = ["KeePassXC", " bitwarden "]
        s.shortcuts["toggle"] = "Ctrl+Alt+C"
        s.show_timestamps = False
        s.save()
        self.assertTrue(self.path.exists())
        loaded = Settings(self.path)
        self.assertEqual(loaded.max_items, 1200)
        self.assertEqual(loaded.theme, "amoled")
        self.assertTrue(loaded.autostart)
        self.assertTrue(loaded.start_minimized)
        self.assertTrue(loaded.clear_on_exit)
        self.assertEqual(loaded.auto_clear_days, 30)
        self.assertEqual(loaded.excluded_apps, ["keepassxc", "bitwarden"])
        self.assertEqual(loaded.shortcuts["toggle"], "Ctrl+Alt+C")
        self.assertFalse(loaded.show_timestamps)

    def test_invalid_values_are_sanitized(self):
        self.path.write_text(
            json.dumps(
                {
                    "max_items": "not a number",
                    "theme": "neon",
                    "auto_clear_days": -5,
                    "excluded_apps": "nope",
                    "shortcuts": {"toggle": 5},
                }
            ),
            encoding="utf-8",
        )
        s = Settings(self.path)
        self.assertEqual(s.max_items, 500)
        self.assertEqual(s.theme, "amoled")
        self.assertEqual(s.auto_clear_days, 0)
        self.assertEqual(s.excluded_apps, [])
        self.assertEqual(s.shortcuts, DEFAULT_SHORTCUTS)

    def test_saved_theme_is_preserved(self):
        for theme_name in ("dark", "light", "amoled"):
            self.path.write_text(json.dumps({"theme": theme_name}), encoding="utf-8")
            s = Settings(self.path)
            self.assertEqual(s.theme, theme_name)
            self.assertEqual(json.loads(self.path.read_text())["theme"], theme_name)

    def test_broken_json_uses_defaults(self):
        self.path.write_text("{broken json", encoding="utf-8")
        s = Settings(self.path)
        self.assertEqual(s.max_items, 500)
        s.save()  # must not raise
        self.assertEqual(json.loads(self.path.read_text())["max_items"], 500)

    def test_normalized_excluded(self):
        s = Settings(self.path)
        s.excluded_apps = ["KeePassXC", "keepassxc", " ", "Bitwarden"]
        self.assertEqual(s.normalized_excluded(), ["keepassxc", "bitwarden"])


class ShortcutParsingTests(unittest.TestCase):
    def test_parse_valid(self):
        self.assertEqual(parse_shortcut("Ctrl+Shift+V"), ("v", 4 | 1))
        self.assertEqual(parse_shortcut("Ctrl+Alt+C"), ("c", 4 | 8))
        self.assertEqual(parse_shortcut("Super+K"), ("k", 64))

    def test_parse_invalid(self):
        self.assertIsNone(parse_shortcut(""))
        self.assertIsNone(parse_shortcut("V"))  # bare key not allowed globally
        self.assertIsNone(parse_shortcut("Ctrl+Foo+V"))
        self.assertIsNone(parse_shortcut("Ctrl++"))


if __name__ == "__main__":
    unittest.main()
