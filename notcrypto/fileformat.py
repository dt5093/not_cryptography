"""The .annoyed file format: MAGIC, one JSON header line, then Enigma-scrambled bytes."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from notcrypto.enigma import EnigmaSettings, random_settings, scramble
from notcrypto.recents import mark_recent

MAGIC = b"NOTCRYPTO1\n"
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
    dest.write_bytes(MAGIC + json.dumps(header).encode() + b"\n" + scramble(data, settings))
    return dest, settings


def read_annoyed(path: Path) -> LockedFile:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise CorruptFileError(f"Can't read that file: {e.strerror or e}") from e
    if not raw.startswith(MAGIC):
        raise CorruptFileError("That isn't an .annoyed file.")
    newline = raw.find(b"\n", len(MAGIC))
    if newline == -1:
        raise CorruptFileError("The file's header is damaged.")
    try:
        header = json.loads(raw[len(MAGIC):newline])
        settings = EnigmaSettings.from_dict(header["settings"])
        name, digest, size = str(header["name"]), str(header["sha256"]), int(header["size"])
        master = header.get("master")
        if master is not None and not isinstance(master, dict):
            raise ValueError("bad master")
    except (ValueError, KeyError, TypeError) as e:
        raise CorruptFileError("The file's header is damaged.") from e
    payload = raw[newline + 1:]
    if len(payload) != size:
        raise CorruptFileError("The file is truncated or damaged.")
    return LockedFile(name, settings, digest, payload, master)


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
