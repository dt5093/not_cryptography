"""Which speakers or headphones the computer is using right now."""

from __future__ import annotations

import ctypes
import sys


def _code(four: str) -> int:
    return int.from_bytes(four.encode(), "big")


class _Address(ctypes.Structure):
    _fields_ = [("selector", ctypes.c_uint32), ("scope", ctypes.c_uint32),
                ("element", ctypes.c_uint32)]


def default_output() -> int | None:
    """The number macOS gives its current sound output (0: there isn't one), or None where we
    can't tell."""
    if sys.platform != "darwin":
        return None
    try:
        core = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        address = _Address(_code("dOut"), _code("glob"), 0)
        device, size = ctypes.c_uint32(0), ctypes.c_uint32(4)
        failed = core.AudioObjectGetPropertyData(
            ctypes.c_uint32(1), ctypes.byref(address), ctypes.c_uint32(0), None,
            ctypes.byref(size), ctypes.byref(device))
        return None if failed else int(device.value)
    except (OSError, AttributeError):
        return None
