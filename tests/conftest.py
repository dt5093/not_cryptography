from __future__ import annotations

import os

# Qt draws into memory during tests: no window pops up, and it works on CI machines.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from textual.app import App


class GameHarness(App):
    """Pushes one game screen and records how it was dismissed."""

    def __init__(self, screen_factory):
        super().__init__()
        self.screen_factory = screen_factory
        self.result: bool | None = None

    def on_mount(self) -> None:
        def done(result: bool | None) -> None:
            self.result = result

        self.push_screen(self.screen_factory(), done)


import os

os.environ.setdefault("NOTCRYPTO_SILENT", "1")


import pytest


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path_factory, monkeypatch):
    """Never touch the real ~/.nc101 during tests."""
    monkeypatch.setenv("NC101_HOME", str(tmp_path_factory.mktemp("nc101home")))
