import struct
import sys
import time

import pytest

from notcrypto import recents
from notcrypto.fileformat import lock_in_place, unlock_file

mac_only = pytest.mark.skipif(sys.platform != "darwin", reason="Finder Recents is macOS only")


def _stamp(path):
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    buf = ctypes.create_string_buffer(16)
    n = libc.getxattr(str(path).encode(), recents.XATTR.encode(), buf, 16, 0, 0)
    assert n == 16
    sec, nsec = struct.unpack("<qq", buf.raw)
    return sec


@mac_only
def test_lock_marks_new_file_as_just_used(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hi")
    locked = lock_in_place(f)
    assert abs(_stamp(locked) - time.time()) < 5


@mac_only
def test_unlock_marks_restored_file_as_just_used(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hi")
    out = unlock_file(lock_in_place(f), remove_locked=True)
    assert abs(_stamp(out) - time.time()) < 5


def test_mark_recent_never_raises(tmp_path):
    recents.mark_recent(tmp_path / "does-not-exist")
