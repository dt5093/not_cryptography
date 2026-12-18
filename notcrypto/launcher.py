"""A quick self-test, used to check a packaged build actually works."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def self_test() -> int:
    """Lock and unlock a temp file, then build the window and every game offscreen."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from notcrypto import audio, sounds
    from notcrypto.fileformat import lock_file, unlock_file
    from notcrypto.games.loteria import CARDS
    from notcrypto.games.piano import KEYMAP
    from notcrypto.gauntlet import GAME_IDS
    from notcrypto.ui import theme
    from notcrypto.ui.games import GAME_WIDGETS
    from notcrypto.ui.games.loteria import card_art_path
    from notcrypto.ui.window import MainWindow

    assert set(GAME_WIDGETS) == set(GAME_IDS), "missing games"
    for track in audio.TRACKS:
        assert len(audio.load_track(track)) > 0, f"missing music: {track}"
    for note in KEYMAP.values():
        assert len(audio.load_note(note)) > 0, f"missing piano note: {note}"
    for sound in sounds.SOUNDS:
        assert len(sounds.render(sound)) > 0, f"broken sound: {sound}"
    for number in range(1, audio.SHOUT + 1):
        assert len(audio.load_call(number)) > 0, f"missing call: {number}"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "test.bin"
        data = os.urandom(4096)
        src.write_bytes(data)
        locked, _ = lock_file(src)
        src.unlink()
        assert unlock_file(locked).read_bytes() == data, "round trip failed"

    app = QApplication.instance() or QApplication([])
    assert len(theme.load_fonts()) == len(theme.FONT_FILES), "missing fonts"
    theme.apply_theme(app)
    assert not QImage(str(theme.mascot_path())).isNull(), "missing mascot"
    for card in CARDS:
        assert not QImage(str(card_art_path(card.number))).isNull(), f"missing art: {card.name}"
    window = MainWindow(fast=True)
    for cls in GAME_WIDGETS.values():
        cls(progress_label="self-test").deleteLater()
    window.deleteLater()
    app.processEvents()
    print("self-test ok")
    return 0
