"""NC101's cartoony look: pastel colors and one app-wide Qt style sheet."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication



def icon_path() -> Path:
    """assets/icon.png, from the source tree or from inside a packaged build."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "assets" / "icon.png"


COLORS: dict[str, str] = {
    "bg": "#1e1b2e",
    "panel": "#2a2440",
    "pink": "#f6b8d1",
    "mint": "#7ee0c3",
    "butter": "#ffd166",
    "lavender": "#c9b8f0",
    "red": "#ff4d6d",
    "ink": "#2a2238",
}

C = COLORS
STYLESHEET = f"""
QWidget {{ background: {C['bg']}; color: {C['lavender']}; font-size: 15px; }}
QLabel {{ background: transparent; }}
QPushButton {{
    background: {C['mint']}; color: {C['ink']}; border: none; border-radius: 14px;
    padding: 10px 22px; font-weight: 700; border-bottom: 4px solid #4fb89a;
}}
QPushButton:hover {{ background: #95ecd2; }}
QPushButton:pressed {{ border-bottom: 1px solid #4fb89a; padding-top: 13px; }}
QPushButton:disabled {{ background: #4a4466; color: #8a80a8; border-bottom-color: #3a3456; }}
QPushButton[kind="pink"] {{ background: {C['pink']}; border-bottom-color: #d68aa8; }}
QPushButton[kind="butter"] {{ background: {C['butter']}; border-bottom-color: #d9a93a; }}
QPushButton[kind="ghost"] {{ background: {C['panel']}; color: {C['lavender']};
    border-bottom-color: #1a1626; }}
QLineEdit {{
    background: {C['panel']}; color: white; border: 2px solid #4a4466; border-radius: 10px;
    padding: 8px 12px;
}}
QLineEdit:focus {{ border-color: {C['pink']}; }}
QTextBrowser, QScrollArea {{ background: {C['panel']}; border: none; border-radius: 16px; }}
QProgressBar {{
    background: {C['panel']}; border: none; border-radius: 12px; height: 24px; text-align: center;
    color: {C['ink']}; font-weight: 700;
}}
QProgressBar::chunk {{ background: {C['pink']}; border-radius: 12px; }}
#game-header {{
    background: {C['pink']}; color: {C['ink']}; font-size: 18px; font-weight: 800;
    padding: 12px; border-radius: 0;
}}
#game-instructions {{ color: {C['lavender']}; padding: 8px 24px; }}
QDialog {{ background: {C['panel']}; }}
"""

FONT_FAMILIES = ["Nunito", "Helvetica Neue", "Segoe UI", "Ubuntu", "DejaVu Sans", "Arial"]


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(STYLESHEET)
    installed = set(QFontDatabase.families())
    font = QFont()
    for family in FONT_FAMILIES:
        if family in installed:
            font.setFamily(family)
            break
    font.setPointSize(13)
    app.setFont(font)
