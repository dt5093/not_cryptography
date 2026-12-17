"""Your master key: set once (Ctrl+D on the home screen), opens any file you lock, no games.

Only a salted fingerprint is stored, in your config and inside each file you lock.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
from pathlib import Path

ITERATIONS = 200_000
MIN_LENGTH = 4


class WrongMasterKey(Exception):
    pass


def config_dir() -> Path:
    if os.environ.get("NC101_HOME"):
        return Path(os.environ["NC101_HOME"])
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "NC101"
    return Path.home() / ".nc101"


def _config_file() -> Path:
    return config_dir() / "config.json"


def _hash(key: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", key.encode(), salt, ITERATIONS).hex()


def make_fingerprint(key: str) -> dict:
    salt = secrets.token_bytes(16)
    return {"salt": salt.hex(), "hash": _hash(key, salt)}


def matches(key: str, fingerprint: dict) -> bool:
    try:
        expected = _hash(key, bytes.fromhex(fingerprint["salt"]))
        return hmac.compare_digest(expected, fingerprint["hash"])
    except (KeyError, ValueError, TypeError):
        return False


def load_fingerprint() -> dict | None:
    try:
        fp = json.loads(_config_file().read_text()).get("master")
    except (OSError, ValueError):
        return None
    return fp if isinstance(fp, dict) else None


def set_master_key(key: str) -> None:
    if len(key) < MIN_LENGTH:
        raise ValueError(f"Master key must be at least {MIN_LENGTH} characters.")
    path = _config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        config = json.loads(path.read_text())
    except (OSError, ValueError):
        config = {}
    config["master"] = make_fingerprint(key)
    path.write_text(json.dumps(config))
    try:
        path.chmod(0o600)
    except OSError:
        pass
