from __future__ import annotations

import os

# Qt draws into memory during tests: no window pops up, and it works on CI machines.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NOTCRYPTO_SILENT", "1")

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path_factory, monkeypatch):
    """Never touch the real ~/.nc101 during tests."""
    monkeypatch.setenv("NC101_HOME", str(tmp_path_factory.mktemp("nc101home")))
