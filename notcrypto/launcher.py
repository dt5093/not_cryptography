"""Bits that make the packaged app friendly: window sizing and a quick self-test."""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from typing import TextIO


def request_terminal_size(cols: int, rows: int, stream: TextIO | None = None,
                          settle: float = 0.3) -> None:
    """Ask the terminal window to grow to cols x rows. Best effort; many terminals ignore it."""
    stream = stream or sys.stdout
    try:
        if not stream.isatty():
            return
        if sys.platform == "win32":
            os.system(f"mode con: cols={cols} lines={rows}")  # classic console window
        else:
            stream.write(f"\x1b[8;{rows};{cols}t")  # xterm window op (Terminal.app, many others)
            stream.flush()
        if settle:
            time.sleep(settle)
    except Exception:
        pass


def self_test() -> int:
    """Lock and unlock a temp file and load every game. Used to check a packaged build."""
    from notcrypto import audio  # noqa: F401
    from notcrypto.fileformat import lock_file, unlock_file
    from notcrypto.games import GAME_SCREENS
    from notcrypto.gauntlet import GAME_IDS

    assert set(GAME_SCREENS) == set(GAME_IDS), "missing games"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "test.bin"
        data = os.urandom(4096)
        src.write_bytes(data)
        locked, _ = lock_file(src)
        src.unlink()
        assert unlock_file(locked).read_bytes() == data, "round trip failed"
    print("self-test ok")
    return 0
