"""The .annoyed file format.

v3 (written now): MAGIC, a short plain-text note saying where to get NC101, NOTE_END, then
the same body as v2.
v2 (still read): MAGIC_V2, a 4-byte header length, the JSON header scrambled with a built-in
Enigma setting (so a text editor shows no file name or key), then the scrambled file.
v1 (still read): MAGIC_V1, one plain JSON header line, then the scrambled file.

None of this is real security: the header key ships inside the app. It stops peeking.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from notcrypto.enigma import EnigmaSettings, random_settings, scramble
from notcrypto.recents import mark_recent

MAGIC_V1 = b"NOTCRYPTO1\n"
MAGIC_V2 = b"NOTCRYPTO2\n"
MAGIC = b"NOTCRYPTO3\n"
NOTE = (b"This file is locked with NC101 (Not-Cryptography 101).\n"
        b"To open it, download NC101 for your computer from:\n"
        b"https://github.com/dt5093/not_cryptography/releases/latest\n"
        b"Open NC101 once, then double-click this file. Then win five games. Good luck.\n")
NOTE_END = b"\n---\n"
HEADER_LEN_BYTES = 4
HEADER_SETTINGS = random_settings(random.Random(1937))
EXTENSION = ".annoyed"
FALLBACK_NAME = "unlocked_file"


class CorruptFileError(Exception):
    """The file is not a valid .annoyed file, or it was damaged."""


@dataclass
class LockedFile:
    original_name: str
    settings: EnigmaSettings
    sha256: str
    payload: bytes
    master: dict | None = None


def unique_path(p: Path, tag: str = "unlocked") -> Path:
    """`p` if free, else `stem (tag).ext`, `stem (tag 2).ext`, ..."""
    if not p.exists():
        return p
    n = 1
    while True:
        label = tag if n == 1 else f"{tag} {n}"
        candidate = p.with_name(f"{p.stem} ({label}){p.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def _safe_name(name: str) -> str:
    """Strip any directory parts (POSIX or Windows style) from a header filename."""
    base = PureWindowsPath(PurePosixPath(name).name).name
    if base in ("", ".", ".."):
        return FALLBACK_NAME
    return base


def lock_file(src: Path, rng: random.Random | None = None,
              master: dict | None = None) -> tuple[Path, EnigmaSettings]:
    data = src.read_bytes()
    settings = random_settings(rng or random.SystemRandom())
    header = {
        "name": src.name,
        "settings": settings.to_dict(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
    }
    if master:
        header["master"] = master
    dest = unique_path(src.with_name(src.name + EXTENSION), tag="locked")
    hidden = scramble(json.dumps(header).encode(), HEADER_SETTINGS)
    dest.write_bytes(MAGIC + NOTE + NOTE_END + len(hidden).to_bytes(HEADER_LEN_BYTES, "big") + hidden
                     + scramble(data, settings))
    return dest, settings


def read_annoyed(path: Path) -> LockedFile:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise CorruptFileError(f"Can't read that file: {e.strerror or e}") from e
    header_bytes, payload = _split(raw)
    try:
        header = json.loads(header_bytes)
        settings = EnigmaSettings.from_dict(header["settings"])
        name, digest, size = str(header["name"]), str(header["sha256"]), int(header["size"])
        master = header.get("master")
        if master is not None and not isinstance(master, dict):
            raise ValueError("bad master")
    except (ValueError, KeyError, TypeError) as e:
        raise CorruptFileError("The file's header is damaged.") from e
    if len(payload) != size:
        raise CorruptFileError("The file is truncated or damaged.")
    return LockedFile(name, settings, digest, payload, master)


def _split(raw: bytes) -> tuple[bytes, bytes]:
    """(header JSON bytes, scrambled payload) from either file version."""
    if raw.startswith(MAGIC):
        end = raw.find(NOTE_END, len(MAGIC))
        if end == -1:
            raise CorruptFileError("The file's header is damaged.")
        return _split_hidden(raw, end + len(NOTE_END))
    if raw.startswith(MAGIC_V2):
        return _split_hidden(raw, len(MAGIC_V2))
    if raw.startswith(MAGIC_V1):
        newline = raw.find(b"\n", len(MAGIC_V1))
        if newline == -1:
            raise CorruptFileError("The file's header is damaged.")
        return raw[len(MAGIC_V1):newline], raw[newline + 1:]
    raise CorruptFileError("That isn't an .annoyed file.")


def _split_hidden(raw: bytes, at: int) -> tuple[bytes, bytes]:
    """A 4-byte length, then the scrambled header, then the payload, starting at `at`."""
    start = at + HEADER_LEN_BYTES
    if len(raw) < start:
        raise CorruptFileError("The file's header is damaged.")
    n = int.from_bytes(raw[at:start], "big")
    if len(raw) < start + n:
        raise CorruptFileError("The file's header is damaged.")
    return scramble(raw[start:start + n], HEADER_SETTINGS), raw[start + n:]


def unlock_file(path: Path, remove_locked: bool = False) -> Path:
    """Write the original next to the .annoyed file. With remove_locked, the .annoyed goes away."""
    locked = read_annoyed(path)
    data = scramble(locked.payload, locked.settings)
    if hashlib.sha256(data).hexdigest() != locked.sha256:
        raise CorruptFileError("The file was tampered with or damaged. Nothing was written.")
    dest = unique_path(path.parent / _safe_name(locked.original_name))
    dest.write_bytes(data)
    mark_recent(dest)
    if remove_locked:
        path.unlink()
    return dest


def lock_in_place(src: Path, master: dict | None = None) -> Path:
    """Replace a file with its .annoyed version. The original is deleted only after the
    locked copy has been read back and proven to unscramble to the exact same bytes."""
    if not src.is_file():
        raise ValueError(f"{src.name} isn't a file.")
    if src.suffix == EXTENSION:
        raise ValueError(f"{src.name} is already locked.")
    original = src.read_bytes()
    dest, _ = lock_file(src, master=master)
    try:
        locked = read_annoyed(dest)
        if scramble(locked.payload, locked.settings) != original:
            raise CorruptFileError("Locking check failed; your file was left alone.")
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    src.unlink()
    mark_recent(dest)
    return dest


def check_master(path: Path, key: str) -> None:
    """Raise WrongMasterKey unless key is the master key this file was locked with."""
    from notcrypto.masterkey import WrongMasterKey, matches

    locked = read_annoyed(path)
    if not locked.master:
        raise WrongMasterKey("This file was locked without a master key. Only the games can open it.")
    if not matches(key, locked.master):
        raise WrongMasterKey("Wrong master key.")


def unlock_with_master(path: Path, key: str) -> Path:
    check_master(path, key)
    return unlock_file(path, remove_locked=True)
