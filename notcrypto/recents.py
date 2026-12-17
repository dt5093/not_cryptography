"""Make a file show up in Finder's Recents.

Recents lists files by their "last opened" date, which macOS keeps in a hidden
attribute. A file we just created has none, so we stamp it with "now".
"""

from __future__ import annotations

import struct
import sys
import time
from pathlib import Path

XATTR = "com.apple.lastuseddate#PS"


def mark_recent(path: Path) -> None:
    """Best effort: macOS only, never raises."""
    if sys.platform != "darwin":
        return
    try:
        import ctypes

        now = time.time()
        value = struct.pack("<qq", int(now), int((now % 1) * 1e9))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.setxattr(str(path).encode(), XATTR.encode(), value, len(value), 0, 0)
    except Exception:
        pass
