"""Themes (dark, AMOLED, light) and the global stylesheet.

Design language: minimal, Apple-inspired, dark surfaces, rounded cards,
soft borders and a single subtle blue accent.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont

ACCENT = "#3B82F6"
ASSETS_PATH = Path(__file__).resolve().parent.parent / "assets"
ASSETS_URL = ASSETS_PATH.as_posix()

_PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "accent": ACCENT,
        "accentHover": "#5B9BFF",
        "accentSoft": "rgba(59, 130, 246, 0.16)",
        "text": "#F5F5F7",
        "textSecondary": "#C7C7CE",
        "muted": "#8E8E98",
        "panelTop": "rgba(21, 21, 25, 250)",
        "panelBottom": "rgba(11, 11, 14, 250)",
        "panelBorder": "rgba(255, 255, 255, 0.08)",
        "card": "rgba(28, 28, 33, 0.92)",
        "cardHover": "rgba(38, 38, 45, 0.96)",
        "cardBorder": "rgba(255, 255, 255, 0.06)",
        "cardHoverBorder": "rgba(255, 255, 255, 0.14)",
        "cardSelected": "rgba(34, 41, 56, 0.96)",
        "cardSelectedBorder": "rgba(59, 130, 246, 0.65)",
        "iconBox": "rgba(255, 255, 255, 0.055)",
        "btnBorder": "rgba(255, 255, 255, 0.16)",
        "hoverBg": "rgba(255, 255, 255, 0.08)",
        "pillBg": "rgba(255, 255, 255, 0.055)",
        "inputBg": "rgba(255, 255, 255, 0.05)",
        "inputFocusBg": "rgba(255, 255, 255, 0.085)",
        "menuBg": "rgba(28, 28, 33, 250)",
        "scrollHandle": "rgba(255, 255, 255, 0.14)",
        "scrollHandleHover": "rgba(255, 255, 255, 0.26)",
        "divider": "rgba(255, 255, 255, 0.14)",
        "danger": "#FF5F57",
        "dangerSoft": "rgba(255, 95, 87, 0.14)",
        "switchTrack": "rgba(255, 255, 255, 0.16)",
        "switchKnob": "#FFFFFF",
        "icon": "#E8E8EE",
        "shadow": "rgba(0, 0, 0, 190)",
        "windowShadow": "rgba(0, 0, 0, 215)",
        "thumbBorder": "rgba(255, 255, 255, 0.10)",
        "floatBg": "#1C1F28",
        "floatHover": "#252935",
        "floatPressed": "#161920",
        "floatBorder": "#2E323E",
        "floatHoverBorder": "#3A3F50",
        "badgeBg": "rgba(59, 130, 246, 0.14)",
        "badgeBorder": "rgba(59, 130, 246, 0.30)",
    },
    "amoled": {
        "accent": ACCENT,
        "accentHover": "#5B9BFF",
        "accentSoft": "rgba(59, 130, 246, 0.18)",
        "text": "#FFFFFF",
        "textSecondary": "#C7C7CE",
        "muted": "#85858F",
        "panelTop": "rgba(8, 8, 10, 255)",
        "panelBottom": "rgba(0, 0, 0, 255)",
        "panelBorder": "rgba(255, 255, 255, 0.08)",
        "card": "rgba(15, 15, 18, 1.0)",
        "cardHover": "rgba(24, 24, 29, 1.0)",
        "cardBorder": "rgba(255, 255, 255, 0.06)",
        "cardHoverBorder": "rgba(255, 255, 255, 0.14)",
        "cardSelected": "rgba(20, 27, 42, 1.0)",
        "cardSelectedBorder": "rgba(59, 130, 246, 0.7)",
        "iconBox": "rgba(255, 255, 255, 0.06)",
        "btnBorder": "rgba(255, 255, 255, 0.16)",
        "hoverBg": "rgba(255, 255, 255, 0.09)",
        "pillBg": "rgba(255, 255, 255, 0.055)",
        "inputBg": "rgba(255, 255, 255, 0.05)",
        "inputFocusBg": "rgba(255, 255, 255, 0.09)",
        "menuBg": "rgba(16, 16, 20, 252)",
        "scrollHandle": "rgba(255, 255, 255, 0.16)",
        "scrollHandleHover": "rgba(255, 255, 255, 0.28)",
        "divider": "rgba(255, 255, 255, 0.14)",
        "danger": "#FF5F57",
        "dangerSoft": "rgba(255, 95, 87, 0.16)",
        "switchTrack": "rgba(255, 255, 255, 0.18)",
        "switchKnob": "#FFFFFF",
        "icon": "#EDEDF2",
        "shadow": "rgba(0, 0, 0, 220)",
        "windowShadow": "rgba(0, 0, 0, 240)",
        "thumbBorder": "rgba(255, 255, 255, 0.10)",
        "floatBg": "#191C24",
        "floatHover": "#232734",
        "floatPressed": "#12141B",
        "floatBorder": "#292D38",
        "floatHoverBorder": "#3A4052",
        "badgeBg": "rgba(59, 130, 246, 0.16)",
        "badgeBorder": "rgba(59, 130, 246, 0.32)",
    },
    "light": {
        "accent": "#0A7AFF",
        "accentHover": "#2B8BFF",
        "accentSoft": "rgba(10, 122, 255, 0.12)",
        "text": "#1D1D1F",
        "textSecondary": "#3A3A3C",
        "muted": "#6E6E73",
        "panelTop": "rgba(250, 250, 252, 252)",
        "panelBottom": "rgba(240, 240, 244, 252)",
        "panelBorder": "rgba(0, 0, 0, 0.08)",
        "card": "rgba(255, 255, 255, 1.0)",
        "cardHover": "rgba(255, 255, 255, 1.0)",
        "cardBorder": "rgba(0, 0, 0, 0.06)",
        "cardHoverBorder": "rgba(0, 0, 0, 0.14)",
        "cardSelected": "rgba(235, 243, 255, 1.0)",
        "cardSelectedBorder": "rgba(10, 122, 255, 0.65)",
        "iconBox": "rgba(0, 0, 0, 0.045)",
        "btnBorder": "rgba(0, 0, 0, 0.14)",
        "hoverBg": "rgba(0, 0, 0, 0.055)",
        "pillBg": "rgba(0, 0, 0, 0.045)",
        "inputBg": "rgba(0, 0, 0, 0.04)",
        "inputFocusBg": "rgba(0, 0, 0, 0.06)",
        "menuBg": "rgba(255, 255, 255, 252)",
        "scrollHandle": "rgba(0, 0, 0, 0.18)",
        "scrollHandleHover": "rgba(0, 0, 0, 0.32)",
        "divider": "rgba(0, 0, 0, 0.12)",
        "danger": "#E5383B",
        "dangerSoft": "rgba(229, 56, 59, 0.10)",
        "switchTrack": "rgba(0, 0, 0, 0.18)",
        "switchKnob": "#FFFFFF",
        "icon": "#2C2C2E",
        "shadow": "rgba(0, 0, 0, 70)",
        "windowShadow": "rgba(0, 0, 0, 105)",
        "thumbBorder": "rgba(0, 0, 0, 0.10)",
        "floatBg": "#FFFFFF",
        "floatHover": "#F2F4F9",
        "floatPressed": "#E8EBF2",
        "floatBorder": "rgba(0, 0, 0, 0.10)",
        "floatHoverBorder": "rgba(0, 0, 0, 0.18)",
        "badgeBg": "rgba(10, 122, 255, 0.10)",
        "badgeBorder": "rgba(10, 122, 255, 0.24)",
    },
}

_current_theme = "amoled"

FONT_FAMILIES = ["Inter", "SF Pro Display", "Cantarell", "Noto Sans", "Ubuntu", "Liberation Sans", "DejaVu Sans"]


def palette(theme: str | None = None) -> dict[str, str]:
    return _PALETTES.get(theme or _current_theme, _PALETTES["amoled"])


def current_theme() -> str:
    return _current_theme


def color(key: str) -> QColor:
    return QColor(palette()[key])


def parse_color(value: str) -> QColor:
    """Parse '#rrggbb', named colors and 'rgba(r, g, b, a)' strings."""
    if value.startswith("rgba"):
        inner = value[value.index("(") + 1 : value.index(")")]
        parts = [p.strip() for p in inner.split(",")]
        try:
            r, g, b = (int(parts[0]), int(parts[1]), int(parts[2]))
            a = int(float(parts[3]) * 255) if len(parts) > 3 else 255
            return QColor(r, g, b, max(0, min(255, a)))
        except (ValueError, IndexError):
            return QColor("#FFFFFF")
    return QColor(value)


def qcolor(key: str) -> QColor:
    return parse_color(palette()[key])


def font(size: int, weight: int = QFont.Weight.Normal) -> QFont:
    f = QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPixelSize(size)
    f.setWeight(QFont.Weight(weight))
    return f


_QSS = """
* { outline: none; }
QWidget { color: %(text)s; font-size: 14px; }
QToolTip { background-color: %(menuBg)s; color: %(text)s; border: 1px solid %(cardBorder)s; padding: 4px 8px; border-radius: 6px; }

/* ---------- main panel ---------- */
QFrame#panel {
    border-radius: 28px;
    border: 1px solid %(panelBorder)s;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 %(panelTop)s, stop:1 %(panelBottom)s);
}
QFrame#divider { background-color: %(divider)s; border: none; }
QLabel#title { font-size: 25px; font-weight: 700; color: %(text)s; letter-spacing: 0.2px; }
QLabel#subtitle { font-size: 13px; color: %(muted)s; }
QFrame#counterPill { background-color: %(badgeBg)s; border: 1px solid %(badgeBorder)s; border-radius: 23px; }
QLabel#counterText { color: %(muted)s; font-size: 12px; background: transparent; }
QLabel#logoImage { background: transparent; }

/* ---------- search ---------- */
QLineEdit#searchInput {
    background-color: %(inputBg)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 19px;
    padding-left: 42px;
    padding-right: 38px;
    color: %(text)s;
    font-size: 14px;
    selection-background-color: %(accent)s;
    selection-color: #FFFFFF;
    min-height: 38px;
}
QLineEdit#searchInput:focus { background-color: %(inputFocusBg)s; border: 1px solid %(cardSelectedBorder)s; }

/* ---------- list ---------- */
QScrollArea#listArea { background: transparent; border: none; }
QStackedWidget { background: transparent; }
QLabel#notice {
    background-color: %(menuBg)s;
    border: 1px solid %(panelBorder)s;
    border-radius: 12px;
    padding: 8px 16px;
    color: %(text)s;
    font-size: 12px;
}
QWidget#listContent { background: transparent; }
QScrollBar:vertical { width: 6px; background: transparent; margin: 2px 0 2px 0; }
QScrollBar::handle:vertical { background: %(scrollHandle)s; border-radius: 3px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: %(scrollHandleHover)s; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; background: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

/* ---------- cards ---------- */
QFrame#card {
    background-color: %(card)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 20px;
}
QFrame#card:hover { background-color: %(cardHover)s; border: 1px solid %(cardHoverBorder)s; }
QFrame#card[selected="true"] { background-color: %(cardSelected)s; border: 1px solid %(cardSelectedBorder)s; }
QLabel#iconBox { background-color: %(iconBox)s; border: none; border-radius: 14px; }
QLabel#cardTitle { color: %(text)s; font-size: 15px; font-weight: 500; }
QLabel#cardMeta { color: %(muted)s; font-size: 12px; }
QLabel#thumb { background: transparent; border-radius: 8px; border: 1px solid %(thumbBorder)s; }

/* ---------- buttons ---------- */
QPushButton#copyBtn {
    background-color: transparent;
    border: 1px solid %(btnBorder)s;
    border-radius: 19px;
}
QPushButton#copyBtn:hover { background-color: %(hoverBg)s; border: 1px solid %(accent)s; }
QPushButton#copyBtn:pressed { background-color: %(accentSoft)s; }
QPushButton#pinBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
}
QPushButton#pinBtn:hover { background-color: %(hoverBg)s; }
QPushButton#pinBtn[pinned="true"] { background-color: %(accentSoft)s; }
QPushButton#pasteBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
}
QPushButton#pasteBtn:hover { background-color: %(hoverBg)s; border: 1px solid %(accent)s; }
QPushButton#pasteBtn:pressed { background-color: %(accentSoft)s; }
QPushButton#categoryBtn {
    background-color: %(floatBg)s;
    border: 1px solid %(floatBorder)s;
    border-radius: 24px;
    padding: 0px 18px 0px 16px;
    color: %(text)s;
    font-size: 14px;
    font-weight: 600;
    text-align: left;
}
QPushButton#categoryBtn:hover { background-color: %(floatHover)s; border: 1px solid %(floatHoverBorder)s; }
QPushButton#categoryBtn:pressed { background-color: %(floatPressed)s; border: 1px solid %(floatBorder)s; }
QPushButton#categoryBtn:focus { border: 1px solid %(accent)s; }
QPushButton#gearBtn {
    background-color: %(floatBg)s;
    border: 1px solid %(floatBorder)s;
    border-radius: 25px;
}
QPushButton#gearBtn:hover { background-color: %(floatHover)s; border: 1px solid %(floatHoverBorder)s; }
QPushButton#gearBtn:pressed { background-color: %(floatPressed)s; border: 1px solid %(floatBorder)s; }
QPushButton#gearBtn:focus { border: 1px solid %(accent)s; }
QPushButton#iconBtn { background: transparent; border: none; border-radius: 14px; }
QPushButton#iconBtn:hover { background-color: %(hoverBg)s; }

/* ---------- empty state ---------- */
QLabel#emptyTitle { color: %(textSecondary)s; font-size: 16px; font-weight: 600; }
QLabel#emptyHint { color: %(muted)s; font-size: 13px; }

/* ---------- menus ---------- */
QMenu {
    background-color: %(menuBg)s;
    border: 1px solid %(panelBorder)s;
    border-radius: 14px;
    padding: 6px;
    color: %(text)s;
}
QMenu::item { padding: 8px 26px 8px 12px; border-radius: 8px; color: %(text)s; font-size: 13px; }
QMenu::item:selected { background-color: %(hoverBg)s; }
QMenu::item:disabled { color: %(muted)s; }
QMenu::icon { padding-left: 8px; }
QMenu::separator { height: 1px; background: %(divider)s; margin: 5px 8px; }

/* ---------- settings dialog ---------- */
QDialog#settingsDialog { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 %(panelTop)s, stop:1 %(panelBottom)s); }
QLabel#dialogTitle { font-size: 21px; font-weight: 700; color: %(text)s; }
QLabel#dialogSubtitle { font-size: 12px; color: %(muted)s; }
QScrollArea#settingsScroll { background: transparent; border: none; }
QWidget#settingsContent { background: transparent; }
QFrame#section { background-color: %(card)s; border: 1px solid %(cardBorder)s; border-radius: 18px; }
QLabel#sectionTitle { color: %(muted)s; font-size: 11px; font-weight: 700; letter-spacing: 1.2px; }
QLabel#settingLabel { color: %(text)s; font-size: 14px; }
QLabel#settingHint { color: %(muted)s; font-size: 11px; }
QLabel#aboutVersion { color: %(text)s; font-size: 18px; font-weight: 700; }
QLabel#aboutTagline { color: %(accent)s; font-size: 13px; font-weight: 600; }
QLabel#aboutText { color: %(muted)s; font-size: 12px; }
QLabel#statusText { color: %(muted)s; font-size: 11px; }
QLabel#warningText { color: #FFB020; font-size: 11px; }
QComboBox, QSpinBox, QLineEdit#settingsInput, QKeySequenceEdit {
    background-color: %(inputBg)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 10px;
    padding: 6px 10px;
    color: %(text)s;
    font-size: 13px;
    min-height: 22px;
    selection-background-color: %(accent)s;
}
QComboBox { padding-right: 28px; }
QSpinBox { padding-right: 24px; }
QComboBox:focus, QSpinBox:focus, QLineEdit#settingsInput:focus, QKeySequenceEdit:focus { border: 1px solid %(cardSelectedBorder)s; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    border: none;
    width: 24px;
    background: transparent;
}
QComboBox::down-arrow { image: url(%(assets)s/icons/arrow-down.png); width: 12px; height: 12px; }
QComboBox QAbstractItemView {
    background-color: %(menuBg)s;
    color: %(text)s;
    border: 1px solid %(panelBorder)s;
    border-radius: 10px;
    padding: 4px;
    outline: none;
    selection-background-color: %(hoverBg)s;
}
QComboBox QAbstractItemView::item { padding: 6px 10px; border-radius: 6px; min-height: 22px; }
QSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 22px;
    border: none;
    background: transparent;
    margin-top: 2px;
}
QSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 22px;
    border: none;
    background: transparent;
    margin-bottom: 2px;
}
QSpinBox::up-arrow { image: url(%(assets)s/icons/arrow-up.png); width: 10px; height: 10px; }
QSpinBox::down-arrow { image: url(%(assets)s/icons/arrow-down.png); width: 10px; height: 10px; }
QPlainTextEdit {
    background-color: %(inputBg)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 12px;
    padding: 8px;
    color: %(text)s;
    font-size: 13px;
    selection-background-color: %(accent)s;
}
QPlainTextEdit:focus { border: 1px solid %(cardSelectedBorder)s; }
QPushButton#primaryBtn {
    background-color: %(accent)s;
    border: none;
    border-radius: 12px;
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 600;
    padding: 9px 18px;
}
QPushButton#primaryBtn:hover { background-color: %(accentHover)s; }
QPushButton#ghostBtn {
    background-color: %(pillBg)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 12px;
    color: %(text)s;
    font-size: 13px;
    font-weight: 600;
    padding: 9px 16px;
}
QPushButton#ghostBtn:hover { background-color: %(hoverBg)s; }
QPushButton#dangerBtn {
    background-color: %(dangerSoft)s;
    border: 1px solid %(danger)s;
    border-radius: 12px;
    color: %(danger)s;
    font-size: 13px;
    font-weight: 600;
    padding: 9px 16px;
}
QPushButton#dangerBtn:hover { background-color: %(danger)s; color: #FFFFFF; }
QPushButton#closeBtn { background: transparent; border: none; border-radius: 16px; }
QPushButton#closeBtn:hover { background-color: %(hoverBg)s; }
QMessageBox { background-color: %(panelTop)s; }
QMessageBox QLabel { color: %(text)s; font-size: 13px; }
QMessageBox QPushButton {
    background-color: %(pillBg)s;
    border: 1px solid %(cardBorder)s;
    border-radius: 10px;
    color: %(text)s;
    padding: 7px 16px;
    min-width: 70px;
    font-size: 13px;
}
QMessageBox QPushButton:hover { background-color: %(hoverBg)s; }
QMessageBox QPushButton:default { background-color: %(accent)s; border: none; color: #FFFFFF; }
"""


def stylesheet(theme: str | None = None) -> str:
    values = dict(palette(theme))
    values["assets"] = ASSETS_URL
    return _QSS % values


def apply_theme(app, theme: str) -> None:
    """Apply the theme to the whole application."""
    global _current_theme
    if theme not in _PALETTES:
        theme = "dark"
    _current_theme = theme
    app.setFont(font(14))
    app.setStyleSheet(stylesheet(theme))
