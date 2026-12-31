import os
import tempfile
import unittest

from core import detector
from core.models import (
    KIND_CODE,
    KIND_COLOR,
    KIND_LINK,
    KIND_MAIL,
    KIND_NUMBER,
    KIND_PATH,
    KIND_TEXT,
)


class DetectorTests(unittest.TestCase):
    def test_plain_text(self):
        self.assertEqual(detector.detect_kind("Hello world, this is a normal sentence."), KIND_TEXT)
        self.assertEqual(detector.detect_kind(""), KIND_TEXT)

    def test_links(self):
        for value in (
            "https://github.com/liderclip",
            "http://example.com/path?q=1",
            "www.example.org",
            "t.me/liderclip",
            "ftp://files.example.com/a.zip",
        ):
            self.assertEqual(detector.detect_kind(value), KIND_LINK, value)

    def test_link_with_spaces_is_text(self):
        self.assertEqual(
            detector.detect_kind("see https://example.com for details"), KIND_TEXT
        )

    def test_code(self):
        cases = [
            "def hello(name):\n    print(name)\n\nhello('x')",
            "#/usr/bin/env python3\nprint('hi')",
            "#!/bin/bash\necho hi",
            "sudo apt install liderclip",
            "const total = items.reduce((a, b) => a + b, 0);",
            "SELECT id, name FROM users WHERE active = 1;",
            "#include <stdio.h>\nint main() { return 0; }",
            "<div class=\"card\">Hello</div>",
            "function add(a, b) {\n  return a + b;\n}",
        ]
        for value in cases:
            self.assertEqual(detector.detect_kind(value), KIND_CODE, value)

    def test_hex_colors(self):
        for value in (
            "#fff",
            "#6C8DFF",
            "#ff0088cc",
            "#191C24\n#292D38",
            "#f00, #0f0, #00f",
        ):
            self.assertEqual(detector.detect_kind(value), KIND_COLOR, value)
        for value in ("#gggggg", "color #fff", "#12345", "#"):
            self.assertNotEqual(detector.detect_kind(value), KIND_COLOR, value)
        self.assertEqual(detector.parse_color("#6C8DFF"), (0x6C, 0x8D, 0xFF, 255))
        self.assertEqual(detector.parse_color("#f0a"), (0xFF, 0x00, 0xAA, 255))

    def test_color_names_and_functions(self):
        self.assertEqual(detector.parse_color("red"), (255, 0, 0, 255))
        self.assertEqual(detector.parse_color("CornflowerBlue"), (0x64, 0x95, 0xED, 255))
        self.assertEqual(detector.parse_color("rgb(108, 141, 255)"), (108, 141, 255, 255))
        self.assertEqual(detector.parse_color("rgba(0, 0, 0, 0.5)"), (0, 0, 0, 128))
        self.assertEqual(detector.parse_color("rgb(100%, 0%, 0%)"), (255, 0, 0, 255))
        self.assertEqual(detector.parse_color("hsl(0, 100%, 50%)"), (255, 0, 0, 255))
        self.assertEqual(detector.parse_color("hsla(120, 100%, 25%, 1)"), (0, 128, 0, 255))
        self.assertEqual(detector.parse_color("hsv(0, 100%, 100%)"), (255, 0, 0, 255))
        self.assertIsNone(detector.parse_color("notacolor"))
        self.assertIsNone(detector.parse_color("rgb(300, 0, 0)"))
        for value in ("red", "#6C8DFF", "rgb(108, 141, 255)", "rgba(0,0,0,.5)", "hsl(210, 100%, 50%)", "red\nblue"):
            self.assertEqual(detector.detect_kind(value), KIND_COLOR, value)
        self.assertEqual(detector.detect_kind("red apple"), KIND_TEXT)

    def test_phone_numbers(self):
        for value in (
            "+1 (555) 123-4567",
            "555-123-4567",
            "+212 6 12 34 56 78",
            "01012345678",
        ):
            self.assertEqual(detector.detect_kind(value), KIND_NUMBER, value)
        for value in ("12345", "2024-05-01", "555-123-4567-8901-1234", "order 1234567"):
            self.assertNotEqual(detector.detect_kind(value), KIND_NUMBER, value)

    def test_emails(self):
        for value in (
            "user@gmail.com",
            "name.surname@outlook.com",
            "user+tag@icloud.com",
            "User <user@example.org>",
            "a@b.co\nc@d.io",
        ):
            self.assertEqual(detector.detect_kind(value), KIND_MAIL, value)
        for value in ("mail me at user@gmail.com", "user@", "@gmail.com", "a b"):
            self.assertNotEqual(detector.detect_kind(value), KIND_MAIL, value)

    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = os.path.join(tmp, "file.txt")
            self.assertEqual(detector.detect_kind(existing), KIND_PATH)
            self.assertEqual(
                detector.detect_kind(f"{existing}\n{os.path.join(tmp, 'other')}"), KIND_PATH
            )
        self.assertEqual(detector.detect_kind("/home/user/Documents/report.pdf"), KIND_PATH)

    def test_kind_for_item_and_size(self):
        self.assertEqual(detector.kind_for_item(None, has_image=True), "image")
        self.assertEqual(detector.kind_for_item("https://example.com"), KIND_LINK)
        self.assertEqual(detector.estimate_size("abc"), 3)
        self.assertEqual(detector.estimate_size(None, image_bytes=42), 42)


if __name__ == "__main__":
    unittest.main()
