"""How NC101 moves: short fades and a dial that settles, or nothing at all when the computer's
"reduce motion" setting is on."""

from __future__ import annotations

import os

from PySide6.QtGui import QGuiApplication

FADE_MS = 220
SETTLE_MS = 600
SLIDE_PX = 12


def reduced() -> bool:
    """Does this person want less movement? NC101_MOTION=full or none overrides it."""
    choice = os.environ.get("NC101_MOTION")
    if choice in ("full", "none"):
        return choice == "none"
    try:
        hints = QGuiApplication.styleHints()
        return "Reduce" in str(hints.accessibility().motionPreference())
    except (AttributeError, RuntimeError):  # older Qt can't tell us
        return False
