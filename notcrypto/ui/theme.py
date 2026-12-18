"""NC101's look: the colors, the three bundled fonts, and one app-wide Qt style sheet."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication


def assets_dir() -> Path:
    """The assets folder, from the source tree or from inside a packaged build."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "assets"


def icon_path() -> Path:
    return assets_dir() / "icon.png"


def mascot_path() -> Path:
    return assets_dir() / "mascot.png"


COLORS: dict[str, str] = {
    "bg": "#0f1513",         # the vault door
    "raised": "#17201d",     # things that sit on it
    "lifted": "#26332e",     # things that sit on those
    "text": "#edf1ec",
    "secondary": "#a3b0a9",  # the dimmest anything readable gets
    "pink": "#f6b8d1",       # the main button, and whatever is selected
    "pink_hover": "#ffcbe1",
    "butter": "#ffd166",     # time, progress, and what you're after
    "red": "#ff5a5f",        # losing
    "ink": "#1b1216",        # text on pink and butter
    "line": "#37403c",       # hairlines, as a solid color
}
C = COLORS
HAIRLINE = (237, 241, 236, 36)  # the same hairline, see-through

# Fonts ---------------------------------------------------------------------------

FONT_FILES = ("Archivo.ttf", "InstrumentSans.ttf", "MartianMono.ttf")
DISPLAY = ["Archivo", "Helvetica Neue", "Segoe UI", "Arial"]
TEXT = ["Instrument Sans", "Helvetica Neue", "Segoe UI", "Arial"]
MONO = ["Martian Mono", "Menlo", "Consolas", "DejaVu Sans Mono", "monospace"]
_loaded = False


def load_fonts() -> list[str]:
    """Register the bundled fonts (once). Returns the families Qt found in them."""
    global _loaded
    if not _loaded:
        for name in FONT_FILES:
            QFontDatabase.addApplicationFont(str(assets_dir() / "fonts" / name))
        _loaded = True
    return [f for f in (DISPLAY[0], TEXT[0], MONO[0]) if f in QFontDatabase.families()]


def _font(families: list[str], px: float, weight: int, width: float) -> QFont:
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(max(1, round(px)))
    f.setWeight(QFont.Weight(weight))
    # These are variable fonts: ask for the exact weight and width.
    f.setVariableAxis(QFont.Tag("wght"), weight)
    f.setVariableAxis(QFont.Tag("wdth"), width)
    return f


def display_font(px: float, weight: int = 800, width: float = 108) -> QFont:
    f = _font(DISPLAY, px, weight, width)
    f.setLetterSpacing(QFont.AbsoluteSpacing, -0.015 * px)
    return f


def text_font(px: float, weight: int = 400) -> QFont:
    return _font(TEXT, px, weight, 100)


def mono_font(px: float, weight: int = 400, width: float = 75) -> QFont:
    f = _font(MONO, px, weight, width)
    f.setStyleHint(QFont.Monospace)
    return f


# The style sheet: colors and shapes only. Fonts are set in code, because style sheets can't
# ask a variable font for a width.

STYLESHEET = f"""
QWidget {{ color: {C['text']}; }}
QMainWindow, QDialog, QMessageBox {{ background: {C['bg']}; }}
QLabel {{ background: transparent; }}
QLineEdit {{
    background: {C['raised']}; color: {C['text']}; border: 1px solid {C['line']};
    border-radius: 4px; padding: 0 14px; min-height: 46px;
    selection-background-color: {C['pink']}; selection-color: {C['ink']};
}}
QLineEdit:focus {{ border: 2px solid {C['pink']}; padding: 0 13px; }}
QTextBrowser {{
    background: transparent; border: none;
    selection-background-color: {C['pink']}; selection-color: {C['ink']};
}}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #4a5650; border-radius: 3px; min-height: 40px;
    margin: 0 2px; }}
QScrollBar::handle:vertical:hover {{ background: {C['secondary']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {C['lifted']}; color: {C['text']}; border: 1px solid {C['line']};
    padding: 6px 8px; }}
"""


def apply_theme(app: QApplication) -> None:
    load_fonts()
    app.setStyleSheet(STYLESHEET)
    app.setFont(text_font(17))
