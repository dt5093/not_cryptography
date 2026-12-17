import hashlib
import json
import os
import random

import pytest

from notcrypto.enigma import random_settings, scramble
from notcrypto.fileformat import (
    MAGIC_V1,
    MAGIC_V2,
    CorruptFileError,
    lock_file,
    read_annoyed,
    unlock_file,
    unique_path,
)


def _lock_and_move(tmp_path, data, name="doc.pdf"):
    """Lock a file, then move the original aside so unlock gets the plain name."""
    src = tmp_path / name
    src.write_bytes(data)
    locked, _ = lock_file(src, random.Random(7))
    return src, locked


def test_round_trip_identical(tmp_path):
    data = os.urandom(10_000)
    src, locked = _lock_and_move(tmp_path, data)
    assert locked.name == "doc.pdf.annoyed"
    assert src.read_bytes() == data  # original untouched
    src.unlink()
    out = unlock_file(locked)
    assert out == tmp_path / "doc.pdf"
    assert out.read_bytes() == data


def test_empty_file_round_trip(tmp_path):
    src, locked = _lock_and_move(tmp_path, b"")
    src.unlink()
    assert unlock_file(locked).read_bytes() == b""


def test_unlock_never_overwrites(tmp_path):
    src, locked = _lock_and_move(tmp_path, b"abc")
    first = unlock_file(locked)
    second = unlock_file(locked)
    assert first.name == "doc (unlocked).pdf"
    assert second.name == "doc (unlocked 2).pdf"
    assert src.read_bytes() == first.read_bytes() == second.read_bytes() == b"abc"


def test_lock_never_overwrites_existing_annoyed(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(b"x")
    (tmp_path / "a.txt.annoyed").write_bytes(b"precious")
    locked, _ = lock_file(src)
    assert locked.name == "a.txt (locked).annoyed"
    assert (tmp_path / "a.txt.annoyed").read_bytes() == b"precious"


def test_locked_file_does_not_contain_plaintext(tmp_path):
    _, locked = _lock_and_move(tmp_path, b"SECRET" * 500)
    assert b"SECRET" not in locked.read_bytes()


def test_read_annoyed_header(tmp_path):
    _, locked = _lock_and_move(tmp_path, b"hello")
    lf = read_annoyed(locked)
    assert lf.original_name == "doc.pdf"
    assert lf.sha256 == hashlib.sha256(b"hello").hexdigest()


def test_bad_magic_raises(tmp_path):
    p = tmp_path / "x.annoyed"
    p.write_bytes(b"%PDF-1.4 not ours")
    with pytest.raises(CorruptFileError):
        read_annoyed(p)


def test_truncated_raises(tmp_path):
    src, locked = _lock_and_move(tmp_path, os.urandom(1000))
    src.unlink()
    raw = locked.read_bytes()
    locked.write_bytes(raw[: len(raw) - 500])
    with pytest.raises(CorruptFileError):
        unlock_file(locked)
    assert not (tmp_path / "doc.pdf").exists()


def test_tampered_payload_raises(tmp_path):
    src, locked = _lock_and_move(tmp_path, os.urandom(1000))
    src.unlink()
    raw = bytearray(locked.read_bytes())
    raw[-1] ^= 0xFF
    locked.write_bytes(bytes(raw))
    with pytest.raises(CorruptFileError):
        unlock_file(locked)
    assert not (tmp_path / "doc.pdf").exists()


def test_garbage_header_raises(tmp_path):
    p = tmp_path / "x.annoyed"
    p.write_bytes(MAGIC_V1 + b"{not json\n" + b"abc")
    with pytest.raises(CorruptFileError):
        read_annoyed(p)


def test_header_path_traversal_sanitized(tmp_path):
    data = b"evil payload"
    s = random_settings(random.Random(1))
    header = {
        "name": "../../evil.txt",
        "settings": s.to_dict(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
    }
    sub = tmp_path / "inbox"
    sub.mkdir()
    p = sub / "evil.annoyed"
    p.write_bytes(MAGIC_V1 + json.dumps(header).encode() + b"\n" + scramble(data, s))
    out = unlock_file(p)
    assert out == sub / "evil.txt"
    assert out.read_bytes() == data


def test_header_name_dot_dot_falls_back(tmp_path):
    data = b"x"
    s = random_settings(random.Random(1))
    header = {"name": "..", "settings": s.to_dict(),
              "sha256": hashlib.sha256(data).hexdigest(), "size": 1}
    p = tmp_path / "w.annoyed"
    p.write_bytes(MAGIC_V1 + json.dumps(header).encode() + b"\n" + scramble(data, s))
    out = unlock_file(p)
    assert out.parent == tmp_path and out.name == "unlocked_file"


def test_unique_path(tmp_path):
    p = tmp_path / "a.txt"
    assert unique_path(p) == p
    p.write_text("x")
    assert unique_path(p) == tmp_path / "a (unlocked).txt"


def test_header_is_hidden(tmp_path):
    """Peeking with a text editor shows no file name, no key, no header words."""
    src = tmp_path / "Secret plans.pdf"
    src.write_bytes(b"plans")
    locked, settings = lock_file(src, random.Random(3))
    raw = locked.read_bytes()
    assert raw.startswith(b"NOTCRYPTO3\n")
    for leak in (b"Secret", b"plans.pdf", b"rotors", b"plugboard", b"sha256", b"name",
                 json.dumps(settings.to_dict()).encode()[:20]):
        assert leak not in raw


def test_old_v1_files_still_unlock(tmp_path):
    data = b"made by NC101 v2.0"
    s = random_settings(random.Random(5))
    header = {"name": "old.txt", "settings": s.to_dict(),
              "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    p = tmp_path / "old.txt.annoyed"
    p.write_bytes(MAGIC_V1 + json.dumps(header).encode() + b"\n" + scramble(data, s))
    out = unlock_file(p)
    assert out.name == "old.txt" and out.read_bytes() == data


def test_v2_header_cut_short_raises(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(b"abc" * 100)
    locked, _ = lock_file(src, random.Random(1))
    p = tmp_path / "cut.annoyed"
    p.write_bytes(locked.read_bytes()[:20])
    with pytest.raises(CorruptFileError):
        read_annoyed(p)


def test_note_tells_people_where_to_get_nc101(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(bytes(range(256)) * 40)
    locked, _ = lock_file(src, random.Random(2))
    top = locked.read_bytes()[:600]
    note = top.split(b"\n---\n")[0].decode("ascii")
    assert "https://github.com/dt5093/not_cryptography/releases/latest" in note
    assert "NC101" in note and "double-click" in note


def test_v2_files_from_2_0_2_still_unlock(tmp_path):
    from notcrypto.fileformat import HEADER_SETTINGS
    data = b"made by NC101 v2.0.2"
    s = random_settings(random.Random(6))
    header = {"name": "mid.txt", "settings": s.to_dict(),
              "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    hidden = scramble(json.dumps(header).encode(), HEADER_SETTINGS)
    p = tmp_path / "mid.txt.annoyed"
    p.write_bytes(MAGIC_V2 + len(hidden).to_bytes(4, "big") + hidden + scramble(data, s))
    out = unlock_file(p)
    assert out.name == "mid.txt" and out.read_bytes() == data
