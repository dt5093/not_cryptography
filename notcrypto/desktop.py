"""Desktop glue: notifications, and tidying up paths that arrive from the outside world."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TITLE = "NC101"
POPUP_TEXT = "This file is encrypted with NC101, would you like to de-encrypt now?"
DECRYPT_BUTTON = "De-encrypt"


def _applescript_string(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _osascript(script: str, timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True,
                          timeout=timeout)


def _message_box(text: str, flags: int) -> int:
    import ctypes

    return ctypes.windll.user32.MessageBoxW(0, text, TITLE, flags)  # type: ignore[attr-defined]


def notify(title: str, message: str, error: bool = False) -> None:
    """A little notification. Best effort: never raises."""
    try:
        if sys.platform == "darwin":
            _osascript(f"display notification {_applescript_string(message)} "
                       f"with title {_applescript_string(title)}", timeout=10)
        elif sys.platform == "win32":
            if error:  # Windows has no simple silent toast; only bother people about failures
                _message_box(message, 0x10)
        else:
            print(f"{title}: {message}")
    except Exception:
        pass


def clean_path(raw: str) -> Path:
    """Accept pasted paths: surrounding quotes, escaped spaces and ~ are all fine."""
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        s = s[1:-1]
    s = s.replace("\\ ", " ")
    return Path(s).expanduser()
