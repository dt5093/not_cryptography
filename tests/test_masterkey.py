import json
import os

import pytest

from notcrypto import masterkey
from notcrypto.fileformat import (
    CorruptFileError,
    lock_file,
    lock_in_place,
    read_annoyed,
    unlock_file,
    unlock_with_master,
)


def test_no_key_by_default():
    assert masterkey.load_fingerprint() is None


def test_set_and_match():
    masterkey.set_master_key("hunter22")
    fp = masterkey.load_fingerprint()
    assert fp and "hunter22" not in json.dumps(fp)
    assert masterkey.matches("hunter22", fp)
    assert not masterkey.matches("hunter23", fp)


def test_config_lives_in_nc101_home():
    masterkey.set_master_key("abcd")
    assert (masterkey.config_dir() / "config.json").exists()
    assert str(masterkey.config_dir()) == os.environ["NC101_HOME"]


def test_short_key_rejected():
    with pytest.raises(ValueError):
        masterkey.set_master_key("abc")


def test_lock_in_place_replaces_original(tmp_path):
    src = tmp_path / "photo.jpg"
    src.write_bytes(b"pixels" * 100)
    out = lock_in_place(src)
    assert out == tmp_path / "photo.jpg.annoyed"
    assert not src.exists()
    assert unlock_file(out).read_bytes() == b"pixels" * 100


def test_lock_in_place_refuses_annoyed_and_folders(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(b"x")
    locked = lock_in_place(src)
    with pytest.raises(ValueError):
        lock_in_place(locked)
    with pytest.raises(ValueError):
        lock_in_place(tmp_path)
    assert locked.exists()


def test_lock_in_place_keeps_original_if_verification_fails(tmp_path, monkeypatch):
    from notcrypto import fileformat

    src = tmp_path / "keep.txt"
    src.write_bytes(b"precious")
    monkeypatch.setattr(fileformat, "scramble", lambda data, s: b"garbage" * 3)
    with pytest.raises(CorruptFileError):
        lock_in_place(src)
    assert src.read_bytes() == b"precious"
    assert not (tmp_path / "keep.txt.annoyed").exists()


def test_unlock_remove_locked(tmp_path):
    src = tmp_path / "doc.txt"
    src.write_bytes(b"hi")
    locked = lock_in_place(src)
    out = unlock_file(locked, remove_locked=True)
    assert out.read_bytes() == b"hi" and not locked.exists()


def test_master_unlock(tmp_path):
    masterkey.set_master_key("open sesame")
    src = tmp_path / "s.txt"
    src.write_bytes(b"secret")
    locked = lock_in_place(src, master=masterkey.load_fingerprint())
    assert read_annoyed(locked).master is not None
    with pytest.raises(masterkey.WrongMasterKey):
        unlock_with_master(locked, "nope nope")
    assert locked.exists()
    out = unlock_with_master(locked, "open sesame")
    assert out.read_bytes() == b"secret" and not locked.exists()


def test_master_unlock_without_fingerprint(tmp_path):
    src = tmp_path / "old.txt"
    src.write_bytes(b"x")
    locked, _ = lock_file(src)
    with pytest.raises(masterkey.WrongMasterKey, match="without a master key"):
        unlock_with_master(locked, "anything")
