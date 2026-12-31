import os
import tempfile
import unittest

from core import detector
from core.models import KIND_CODE, KIND_COLOR, KIND_LINK, KIND_PATH, KIND_TEXT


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
        self.assertEqual(detector.parse_hex_color("#6C8DFF"), (0x6C, 0x8D, 0xFF, 255))
        self.assertEqual(detector.parse_hex_color("#f0a"), (0xFF, 0x00, 0xAA, 255))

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
