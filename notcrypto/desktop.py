"""Desktop glue: popups, notifications, and opening the game in a terminal window."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

TITLE = "NC101"
POPUP_TEXT = "This file is encrypted with NC101, would you like to de-encrypt now?"
DECRYPT_BUTTON = "De-encrypt"


def app_command() -> list[str]:
    """The command that runs this app again (the packaged binary, or python + script)."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, str(Path(__file__).resolve().parent.parent / "notcrypto.py")]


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


def ask_decrypt(name: str) -> bool:
    """The 'would you like to de-encrypt now?' popup. True if they said yes."""
    text = f"{POPUP_TEXT}\n\n{name}"
    if sys.platform == "darwin":
        result = _osascript(
            f"display dialog {_applescript_string(text)} with title {_applescript_string(TITLE)} "
            f'buttons {{"Not now", "{DECRYPT_BUTTON}"}} default button "{DECRYPT_BUTTON}" '
            "with icon caution")
        return result.returncode == 0 and DECRYPT_BUTTON in result.stdout
    if sys.platform == "win32":
        return _message_box(text, 0x4 | 0x20) == 6  # MB_YESNO | MB_ICONQUESTION -> IDYES
    return input(f"{text} [y/N] ").strip().lower().startswith("y")


# The packaged app keeps private settings in the environment, including the path of a temp
# folder that is deleted when it exits. A fresh copy must never see them, or it crashes
# looking for that folder.
PYI_VARS = ("_PYI_APPLICATION_HOME_DIR", "_PYI_ARCHIVE_FILE", "_PYI_PARENT_PROCESS_LEVEL",
            "_PYI_SPLASH_IPC", "_MEIPASS2")


def clean_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items()
            if not (k.startswith("_PYI") or k.startswith("_MEI"))}


def terminal_script(argv: list[str]) -> str:
    """A self-deleting .command script that runs argv in Terminal."""
    return ('#!/bin/sh\nrm -f "$0"\nclear\n'
            f"unset {' '.join(PYI_VARS)}\n"
            "PYINSTALLER_RESET_ENVIRONMENT=1 exec "
            + " ".join(shlex.quote(a) for a in argv) + "\n")


def open_in_terminal(args: list[str]) -> None:
    """Run the app with args in a new Terminal window (macOS, when we have no terminal)."""
    fd, path = tempfile.mkstemp(suffix=".command", prefix="nc101-")
    with os.fdopen(fd, "w") as f:
        f.write(terminal_script(app_command() + args))
    os.chmod(path, 0o755)
    # If Terminal isn't running, it starts with our environment: hand it a clean one.
    subprocess.run(["open", "-a", "Terminal", path], check=False, env=clean_env())


def run_here(start_path: Path | None) -> None:
    from notcrypto.app import MIN_H, MIN_W, NotCryptoApp
    from notcrypto.launcher import request_terminal_size

    request_terminal_size(MIN_W + 10, MIN_H + 3)
    NotCryptoApp(start_path=start_path).run()


def start_unlock(path: Path) -> None:
    """Open the game on this file: right here if we're in a terminal, else in a new Terminal."""
    if sys.stdin.isatty() or sys.platform != "darwin":
        run_here(path)
    else:
        open_in_terminal([str(path)])
