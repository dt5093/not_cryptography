from __future__ import annotations

import os

# Qt draws into memory during tests: no window pops up, and it works on CI machines.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NOTCRYPTO_SILENT", "1")

os.environ.setdefault("NC101_MOTION", "full")  # whatever this computer's motion setting is

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path_factory, monkeypatch):
    """Never touch the real ~/.nc101 during tests."""
    monkeypatch.setenv("NC101_HOME", str(tmp_path_factory.mktemp("nc101home")))


@pytest.fixture
def qtbot(qtbot):
    """Hold on to every window until the test is cleaned up. pytest-qt only keeps weak
    references, so after a test function returned, garbage collection could destroy its window
    in the middle of the final repaint and crash Python."""
    kept, add = [], qtbot.addWidget

    def add_and_keep(widget, **kwargs):
        kept.append(widget)
        add(widget, **kwargs)

    qtbot.addWidget = add_and_keep
    return qtbot
