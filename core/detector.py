"""Clipboard content detection: text, link, code or file path."""

from __future__ import annotations

import colorsys
import os
import re

from core.models import (
    KIND_CODE,
    KIND_COLOR,
    KIND_IMAGE,
    KIND_LINK,
    KIND_MAIL,
    KIND_NUMBER,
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

# CSS named colors: common names people copy as color values.
_NAMED_COLORS: dict[str, str] = {
    "aliceblue": "#f0f8ff", "antiquewhite": "#faebd7", "aqua": "#00ffff",
    "aquamarine": "#7fffd4", "azure": "#f0ffff", "beige": "#f5f5dc",
    "bisque": "#ffe4c4", "black": "#000000", "blanchedalmond": "#ffebcd",
    "blue": "#0000ff", "blueviolet": "#8a2be2", "brown": "#a52a2a",
    "burlywood": "#deb887", "cadetblue": "#5f9ea0", "chartreuse": "#7fff00",
    "chocolate": "#d2691e", "coral": "#ff7f50", "cornflowerblue": "#6495ed",
    "cornsilk": "#fff8dc", "crimson": "#dc143c", "cyan": "#00ffff",
    "darkblue": "#00008b", "darkcyan": "#008b8b", "darkgoldenrod": "#b8860b",
    "darkgray": "#a9a9a9", "darkgreen": "#006400", "darkgrey": "#a9a9a9",
    "darkkhaki": "#bdb76b", "darkmagenta": "#8b008b", "darkolivegreen": "#556b2f",
    "darkorange": "#ff8c00", "darkorchid": "#9932cc", "darkred": "#8b0000",
    "darksalmon": "#e9967a", "darkseagreen": "#8fbc8f", "darkslateblue": "#483d8b",
    "darkslategray": "#2f4f4f", "darkslategrey": "#2f4f4f", "darkturquoise": "#00ced1",
    "darkviolet": "#9400d3", "deeppink": "#ff1493", "deepskyblue": "#00bfff",
    "dimgray": "#696969", "dimgrey": "#696969", "dodgerblue": "#1e90ff",
    "firebrick": "#b22222", "floralwhite": "#fffaf0", "forestgreen": "#228b22",
    "fuchsia": "#ff00ff", "gainsboro": "#dcdcdc", "ghostwhite": "#f8f8ff",
    "gold": "#ffd700", "goldenrod": "#daa520", "gray": "#808080",
    "green": "#008000", "greenyellow": "#adff2f", "grey": "#808080",
    "honeydew": "#f0fff0", "hotpink": "#ff69b4", "indianred": "#cd5c5c",
    "indigo": "#4b0082", "ivory": "#fffff0", "khaki": "#f0e68c",
    "lavender": "#e6e6fa", "lavenderblush": "#fff0f5", "lawngreen": "#7cfc00",
    "lemonchiffon": "#fffacd", "lightblue": "#add8e6", "lightcoral": "#f08080",
    "lightcyan": "#e0ffff", "lightgoldenrodyellow": "#fafad2", "lightgray": "#d3d3d3",
    "lightgreen": "#90ee90", "lightgrey": "#d3d3d3", "lightpink": "#ffb6c1",
    "lightsalmon": "#ffa07a", "lightseagreen": "#20b2aa", "lightskyblue": "#87cefa",
    "lightslategray": "#778899", "lightslategrey": "#778899", "lightsteelblue": "#b0c4de",
    "lightyellow": "#ffffe0", "lime": "#00ff00", "limegreen": "#32cd32",
    "linen": "#faf0e6", "magenta": "#ff00ff", "maroon": "#800000",
    "mediumaquamarine": "#66cdaa", "mediumblue": "#0000cd", "mediumorchid": "#ba55d3",
    "mediumpurple": "#9370db", "mediumseagreen": "#3cb371", "mediumslateblue": "#7b68ee",
    "mediumspringgreen": "#00fa9a", "mediumturquoise": "#48d1cc", "mediumvioletred": "#c71585",
    "midnightblue": "#191970", "mintcream": "#f5fffa", "mistyrose": "#ffe4e1",
    "moccasin": "#ffe4b5", "navajowhite": "#ffdead", "navy": "#000080",
    "oldlace": "#fdf5e6", "olive": "#808000", "olivedrab": "#6b8e23",
    "orange": "#ffa500", "orangered": "#ff4500", "orchid": "#da70d6",
    "palegoldenrod": "#eee8aa", "palegreen": "#98fb98", "paleturquoise": "#afeeee",
    "palevioletred": "#db7093", "papayawhip": "#ffefd5", "peachpuff": "#ffdab9",
    "peru": "#cd853f", "pink": "#ffc0cb", "plum": "#dda0dd",
    "powderblue": "#b0e0e6", "purple": "#800080", "rebeccapurple": "#663399",
    "red": "#ff0000", "rosybrown": "#bc8f8f", "royalblue": "#4169e1",
    "saddlebrown": "#8b4513", "salmon": "#fa8072", "sandybrown": "#f4a460",
    "seagreen": "#2e8b57", "seashell": "#fff5ee", "sienna": "#a0522d",
    "silver": "#c0c0c0", "skyblue": "#87ceeb", "slateblue": "#6a5acd",
    "slategray": "#708090", "slategrey": "#708090", "snow": "#fffafa",
    "springgreen": "#00ff7f", "steelblue": "#4682b4", "tan": "#d2b48c",
    "teal": "#008080", "thistle": "#d8bfd8", "tomato": "#ff6347",
    "turquoise": "#40e0d0", "violet": "#ee82ee", "wheat": "#f5deb3",
    "white": "#ffffff", "whitesmoke": "#f5f5f5", "yellow": "#ffff00",
    "yellowgreen": "#9acd32",
}

_COLOR_TOKEN_RE = re.compile(r"(?:rgba?|hsla?|hsva?|hsba?)\([^)]*\)|[^\s,;]+", re.IGNORECASE)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'=-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")

_PHONE_RE = re.compile(r"^\+?[0-9][0-9\s().-]{5,}[0-9]$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$|^\d{1,2}[/.]\d{1,2}[/.]\d{2,4}$")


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


def _parse_hex(token: str) -> tuple[int, int, int, int]:
    digits = token[1:]
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits)
    r = int(digits[0:2], 16)
    g = int(digits[2:4], 16)
    b = int(digits[4:6], 16)
    a = int(digits[6:8], 16) if len(digits) == 8 else 255
    return r, g, b, a


def _clamp_byte(value: float) -> int:
    return max(0, min(255, int(round(value))))


def _rgb_channel(part: str) -> int | None:
    try:
        if part.endswith("%"):
            value = float(part[:-1]) * 255.0 / 100.0
        else:
            value = float(part)
    except ValueError:
        return None
    if value < 0 or value > 255:
        return None
    return _clamp_byte(value)


def _ratio(part: str, require_percent: bool = False) -> float | None:
    try:
        if part.endswith("%"):
            value = float(part[:-1]) / 100.0
        elif require_percent:
            return None
        else:
            value = float(part)
    except ValueError:
        return None
    if value < 0 or value > 1:
        return None
    return value


def _alpha_byte(part: str) -> int | None:
    ratio = _ratio(part)
    if ratio is None:
        return None
    return _clamp_byte(ratio * 255.0)


def parse_color(text: str) -> tuple[int, int, int, int] | None:
    """Return (r, g, b, a) for a color value, or None.

    Accepts hex (#RGB, #RGBA, #RRGGBB, #RRGGBBAA), CSS color names,
    rgb()/rgba(), hsl()/hsla() and hsv()/hsva()/hsb()/hsba().
    """
    value = (text or "").strip().rstrip(",;")
    if not value:
        return None
    if _HEX_COLOR_RE.match(value):
        return _parse_hex(value)
    named = _NAMED_COLORS.get(value.lower())
    if named:
        return _parse_hex(named)
    match = re.match(r"^(rgba?|hsla?|hsva?|hsba?)\((.*)\)$", value, re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    name = match.group(1).lower()
    parts = [p for p in re.split(r"[\s,/]+", match.group(2).strip()) if p]
    if len(parts) not in (3, 4):
        return None
    alpha = _alpha_byte(parts[3]) if len(parts) == 4 else 255
    if alpha is None:
        return None
    try:
        if name.startswith("rgb"):
            channels = [_rgb_channel(p) for p in parts[:3]]
            if any(c is None for c in channels):
                return None
            r, g, b = channels  # type: ignore[misc]
        elif name.startswith("hsl"):
            hue = float(parts[0].lower().rstrip("deg")) % 360.0
            sat = _ratio(parts[1], require_percent=True)
            light = _ratio(parts[2], require_percent=True)
            if sat is None or light is None:
                return None
            fr, fg, fb = colorsys.hls_to_rgb(hue / 360.0, light, sat)
            r, g, b = _clamp_byte(fr * 255), _clamp_byte(fg * 255), _clamp_byte(fb * 255)
        else:
            hue = float(parts[0].lower().rstrip("deg")) % 360.0
            sat = _ratio(parts[1], require_percent=True)
            val = _ratio(parts[2], require_percent=True)
            if sat is None or val is None:
                return None
            fr, fg, fb = colorsys.hsv_to_rgb(hue / 360.0, sat, val)
            r, g, b = _clamp_byte(fr * 255), _clamp_byte(fg * 255), _clamp_byte(fb * 255)
    except ValueError:
        return None
    return r, g, b, alpha


def first_color(text: str) -> tuple[int, int, int, int] | None:
    """Return the first valid color value in the text, or None."""
    for token in _COLOR_TOKEN_RE.findall(text or ""):
        parsed = parse_color(token)
        if parsed is not None:
            return parsed
    return None


def looks_like_hex_color(text: str) -> bool:
    """True when the text is one hex color or a short list of hex colors."""
    value = text.strip()
    if not value:
        return False
    tokens = [token for token in re.split(r"[\s,;]+", value) if token]
    if not tokens or len(tokens) > 50:
        return False
    return all(_HEX_COLOR_RE.match(token) for token in tokens)


def looks_like_color(text: str) -> bool:
    """True when the text is one color value or a short list of colors."""
    value = text.strip()
    if not value or len(value) > 600:
        return False
    tokens = _COLOR_TOKEN_RE.findall(value)
    if not tokens or len(tokens) > 50:
        return False
    return all(parse_color(token) is not None for token in tokens)


def looks_like_mail(text: str) -> bool:
    """True when the text is one email address or a short list of them."""
    value = text.strip()
    if not value or len(value) > 2000:
        return False
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    if not lines or len(lines) > 50:
        return False
    seen = 0
    for line in lines:
        angled = re.match(r"^[^<>]*<([^<>]+)>$", line)
        if angled:
            candidates = [angled.group(1).strip()]
        else:
            candidates = [t.strip("<>()[]{}\"'") for t in re.split(r"[\s,;]+", line) if t]
        for candidate in candidates:
            if not _EMAIL_RE.match(candidate):
                return False
            seen += 1
    return seen > 0


def looks_like_number(text: str) -> bool:
    """True when the text is one phone number or a short list of them."""
    value = text.strip()
    if not value or len(value) > 120:
        return False
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    if not lines or len(lines) > 10:
        return False
    for line in lines:
        if _DATE_RE.match(line) or not _PHONE_RE.match(line):
            return False
        digits = sum(1 for ch in line if ch.isdigit())
        if digits < 7 or digits > 15:
            return False
        if "--" in line or ".." in line:
            return False
    return True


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
    if looks_like_mail(text):
        return KIND_MAIL
    if looks_like_url(text):
        return KIND_LINK
    if looks_like_color(text):
        return KIND_COLOR
    if looks_like_number(text):
        return KIND_NUMBER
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
