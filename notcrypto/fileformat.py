"""The .annoyed file format: MAGIC, one JSON header line, then Enigma-scrambled bytes."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from notcrypto.enigma import EnigmaSettings, random_settings, scramble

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


def lock_file(src: Path, rng: random.Random | None = None) -> tuple[Path, EnigmaSettings]:
    data = src.read_bytes()
    settings = random_settings(rng or random.SystemRandom())
    header = {
        "name": src.name,
        "settings": settings.to_dict(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
    }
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
    except (ValueError, KeyError, TypeError) as e:
        raise CorruptFileError("The file's header is damaged.") from e
    payload = raw[newline + 1:]
    if len(payload) != size:
        raise CorruptFileError("The file is truncated or damaged.")
    return LockedFile(name, settings, digest, payload)


def unlock_file(path: Path) -> Path:
    locked = read_annoyed(path)
    data = scramble(locked.payload, locked.settings)
    if hashlib.sha256(data).hexdigest() != locked.sha256:
        raise CorruptFileError("The file was tampered with or damaged. Nothing was written.")
    dest = unique_path(path.parent / _safe_name(locked.original_name))
    dest.write_bytes(data)
    return dest
