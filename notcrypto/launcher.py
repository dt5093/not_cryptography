"""A quick self-test, used to check a packaged build actually works."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def self_test() -> int:
    """Lock and unlock a temp file, then build the window and every game offscreen."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from notcrypto import audio
    from notcrypto.fileformat import lock_file, unlock_file
    from notcrypto.games.piano import KEYMAP
    from notcrypto.gauntlet import GAME_IDS
    from notcrypto.ui.games import GAME_WIDGETS
    from notcrypto.ui.window import MainWindow

    assert set(GAME_WIDGETS) == set(GAME_IDS), "missing games"
    for track in audio.TRACKS:
        assert len(audio.load_track(track)) > 0, f"missing music: {track}"
    for note in KEYMAP.values():
        assert len(audio.load_note(note)) > 0, f"missing piano note: {note}"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "test.bin"
        data = os.urandom(4096)
        src.write_bytes(data)
        locked, _ = lock_file(src)
        src.unlink()
        assert unlock_file(locked).read_bytes() == data, "round trip failed"

    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast=True)
    for cls in GAME_WIDGETS.values():
        cls(progress_label="self-test").deleteLater()
    window.deleteLater()
    app.processEvents()
    print("self-test ok")
    return 0
