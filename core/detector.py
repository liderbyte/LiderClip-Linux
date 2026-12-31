"""Clipboard content detection: text, link, code or file path."""

from __future__ import annotations

import os
import re

from core.models import (
    KIND_CODE,
    KIND_COLOR,
    KIND_IMAGE,
    KIND_LINK,
    KIND_PATH,
    KIND_TEXT,
)

_URL_RE = re.compile(
    r"^(?:https?|ftp|ftps|ssh|git|file|mailto|tel|magnet|irc|ircs|sftp|smb|ws|wss)://\S+$"
    r"|^www\.[^\s]+\.[a-z]{2,}(?:/\S*)?$",
    re.IGNORECASE,
)

_DOMAIN_RE = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}(?::\d{1,5})?(?:/\S*)?$",
    re.IGNORECASE,
)

_PATH_LINE_RE = re.compile(r"^(?:~|\.{1,2})?/[^\0\n]+$|^[A-Za-z]:\\[^\0\n]+$")

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


_CODE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^#!/(?:usr|bin|env)\b"),
    re.compile(r"\b(?:def|class)\s+[A-Za-z_]\w*\s*[\(:]"),
    re.compile(r"\b(?:import|from)\s+[A-Za-z_][\w.]*\s*(?:import\b|$)"),
    re.compile(r"\bfunction\s+[A-Za-z_$]\w*\s*\("),
    re.compile(r"\b(?:const|let|var)\s+[A-Za-z_$]\w*\s*="),
    re.compile(r"\b(?:public|private|protected|static)\s+(?:static\s+)?[A-Za-z_<>\[\]]+\s+\w+\s*\("),
    re.compile(r"\b(?:fn|func|pub\s+fn|impl|struct|enum|interface|type)\s+\w+"),
    re.compile(r"#include\s*[<\"].+[>\"]"),
    re.compile(r"\b(?:SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM|CREATE\s+TABLE)\b.*\b(?:FROM|INTO|SET|TABLE|VALUES)\b", re.IGNORECASE),
    re.compile(r"\b(?:console\.log|print|printf|echo|puts|fmt\.Print)\s*\("),
    re.compile(r"</?[a-zA-Z][\w:-]*(?:\s[^<>]*)?/?>"),
    re.compile(r"=>|::|->|\)\s*\{\s*$|\}\s*;?\s*$"),
)

_HTML_RE = re.compile(r"</?[a-zA-Z][\w:-]*(?:\s[^<>]*)?/?>")

_SQL_RE = re.compile(
    r"^(?:SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM|CREATE\s+(?:TABLE|INDEX|VIEW)|ALTER\s+TABLE|DROP\s+TABLE)\b"
    r"[\s\S]*\b(?:FROM|INTO|SET|TABLE|VALUES|WHERE)\b",
    re.IGNORECASE,
)

_SHELL_RE = re.compile(
    r"^\s*(?:sudo\s+)?(?:apt|apt-get|dnf|yum|pacman|pip3?|npm|yarn|docker|git|systemctl|"
    r"cd|ls|mkdir|rm|cp|mv|chmod|curl|wget|make|cmake)\s+[\w./-]+",
    re.MULTILINE,
)


def looks_like_url(text: str) -> bool:
    value = text.strip()
    if not value or len(value) > 4096 or any(ch.isspace() for ch in value):
        return False
    if _URL_RE.match(value):
        return True
    # Bare domains such as "github.com/liderclip" or "t.me/liderclip".
    return bool(_DOMAIN_RE.match(value))


def looks_like_hex_color(text: str) -> bool:
    """True when the text is one hex color or a short list of hex colors."""
    value = text.strip()
    if not value:
        return False
    tokens = [token for token in re.split(r"[\s,;]+", value) if token]
    if not tokens or len(tokens) > 50:
        return False
    return all(_HEX_COLOR_RE.match(token) for token in tokens)


def parse_hex_color(text: str) -> tuple[int, int, int, int] | None:
    """Return (r, g, b, a) for the first hex color in the text, or None."""
    value = text.strip()
    token = re.split(r"[\s,;]+", value)[0] if value else ""
    if not _HEX_COLOR_RE.match(token):
        return None
    digits = token[1:]
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits)
    r = int(digits[0:2], 16)
    g = int(digits[2:4], 16)
    b = int(digits[4:6], 16)
    a = int(digits[6:8], 16) if len(digits) == 8 else 255
    return r, g, b, a


def looks_like_path(text: str) -> bool:
    value = text.strip()
    if not value:
        return False
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    if not lines or len(lines) > 50:
        return False
    if len(lines) == 1:
        line = lines[0]
        if not _PATH_LINE_RE.match(line):
            return False
        expanded = os.path.expanduser(line)
        if os.path.exists(expanded):
            return True
        # A non-existing path still counts when it looks like a deep path.
        return bool(re.search(r"[/\\].+[/\\].+", line))
    return all(_PATH_LINE_RE.match(line) for line in lines)


def looks_like_code(text: str) -> bool:
    value = text
    if len(value) < 4:
        return False
    if _CODE_PATTERNS[0].match(value.strip()):
        return True
    if _SHELL_RE.search(value):
        return True
    if _SQL_RE.match(value.strip()):
        return True
    if _HTML_RE.search(value):
        return True
    score = 0
    for pattern in _CODE_PATTERNS[1:]:
        if pattern.search(value):
            score += 1
    if score >= 2:
        return True
    # A single strong signal plus structural characters.
    stripped = value.strip()
    structural = 0
    if "\n" in stripped:
        structural += 1
    if any(ch in stripped for ch in "{}();"):
        structural += 1
    if any(line.startswith(("    ", "\t")) for line in stripped.splitlines()):
        structural += 1
    if score >= 1 and structural >= 2:
        return True
    return False


def detect_kind(text: str) -> str:
    """Classify plain text into a clipboard category."""
    if not text or not text.strip():
        return KIND_TEXT
    if looks_like_url(text):
        return KIND_LINK
    if looks_like_hex_color(text):
        return KIND_COLOR
    if looks_like_code(text):
        return KIND_CODE
    if looks_like_path(text):
        return KIND_PATH
    return KIND_TEXT


def kind_for_item(text: str | None, has_image: bool = False) -> str:
    if has_image:
        return KIND_IMAGE
    return detect_kind(text or "")


def estimate_size(text: str | None, image_bytes: int = 0) -> int:
    if image_bytes:
        return image_bytes
    return len((text or "").encode("utf-8", "ignore"))
