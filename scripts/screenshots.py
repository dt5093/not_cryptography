"""Save a picture of every NC101 page and game, drawn offscreen, at two window sizes.

    python scripts/screenshots.py OUTPUT_FOLDER
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NOTCRYPTO_SILENT", "1")
os.environ["NC101_MOTION"] = "none"
os.environ["NC101_HOME"] = tempfile.mkdtemp()      # never read this computer's real settings
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from notcrypto.app import make_app  # noqa: E402
from notcrypto.enigma import random_settings  # noqa: E402
from notcrypto.games.piano import KEYMAP  # noqa: E402
from notcrypto.ui import dialogs  # noqa: E402
from notcrypto.ui.dialogs import DecryptDialog, MasterChoiceDialog, MasterKeyDialog, NoDialog, SkipQuizDialog  # noqa: E402
from notcrypto.ui.games import GAME_WIDGETS  # noqa: E402
from notcrypto.ui.window import MainWindow  # noqa: E402

SIZES = [(1100, 800), (900, 680)]


def play_a_bit(game_id: str, game) -> None:
    """Get each game into the middle of things."""
    if game_id == "minesweeper":
        game.handle_result(game.model.reveal(9, 7))
        for x, y in ((0, 0), (1, 3), (20, 5)):
            game.model.toggle_flag(x, y)
        game.update_counter()
    elif game_id == "safecracker":
        n = 0
        while game.model.step == 0 and n < 200:
            game.turn(+1 if game.last_result != "click" else -1)
            n += 1
        game.advance(18)
    elif game_id == "colorbynumber":
        for y in range(8):
            for x in range(game.grid.cols):
                game.model.paint(x, y, game.model.target[y][x])
        game.select(3)
    elif game_id == "piano":
        game.play(next(k for k, n in KEYMAP.items() if n == game.model.melody.notes[0]))
    elif game_id == "pleasewait":
        game.model.pos = 0.37
        game.refresh()
    elif game_id == "loteria":
        game._timer.stop()
        game.advance(1.6)
        for _ in range(11):
            cell = game.game.you.where(game.game.current)
            if cell:
                game.mark(*cell)
            game.advance(3.01)
        game.game.opponents[0].line = "abuela my phone is at 4%"
        game.refresh()


def play_box(window) -> MasterKeyDialog:
    """The key box as you'd see it once a key is set (without touching the real one)."""
    real, dialogs.load_fingerprint = dialogs.load_fingerprint, lambda: {"salt": "", "hash": ""}
    try:
        return MasterKeyDialog(window, None, False, can_play=True)
    finally:
        dialogs.load_fingerprint = real


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    app = make_app()
    for w, h in SIZES:
        window = MainWindow(rng=random.Random(1), fast=True)
        window.resize(w, h)
        window.show()

        def shot(name: str, widget=window) -> None:
            app.processEvents()
            widget.grab().save(str(out / f"{name}-{w}.png"))

        for name in ("terms", "quiz", "home", "lock", "unlock", "arcade"):
            window.show_page(name)
            shot(f"page-{name}")
        arcade = window.page("arcade")
        window.show_page("arcade")
        arcade.play("colorbynumber")
        shot("page-arcade-game")
        window.page("terms").read_again(1)
        window.show_page("terms")
        shot("page-failed-quiz")
        window.page("lock")._done((Path("/Users/you/Documents/holiday-photos.zip.annoyed"),
                                   random_settings(random.Random(1))))
        window.show_page("lock")
        shot("page-locked")
        download = window.page("download")
        download.run_s = 1e6
        download.start()
        download._t0 -= 0.62 * 1e6
        download._tick()
        window.show_page("download")
        shot("page-download")
        download._timer.stop()

        gauntlet = window.page("gauntlet")
        gauntlet.gauntlet.index = 2
        gauntlet.failures = 1
        gauntlet.lobby.home_button.hide()
        gauntlet._announce("Nice. Don't get cocky.")
        window.show_page("gauntlet")
        gauntlet.save_button.show()
        gauntlet.save_button.raise_()
        shot("page-lobby")
        gauntlet._finished("Unlocked. holiday-photos.zip is back.",
                           Path("/Users/you/Documents/holiday-photos.zip"))
        shot("page-unlocked")
        gauntlet.save_button.show()
        for game_id, cls in GAME_WIDGETS.items():
            kw = {"rng": random.Random(1)} if game_id != "pleasewait" else {}
            if game_id == "piano":
                kw["boot_seconds"] = 0
            game = cls(progress_label="Game 3/6", **kw)
            gauntlet.inner.addWidget(game)
            gauntlet.inner.change_to(game)
            app.processEvents()
            play_a_bit(game_id, game)
            shot(f"game-{game_id}")
            if game_id == "piano":
                game.toggle_mercy()
                shot("game-piano-sheet")
            gauntlet.inner.removeWidget(game)
            game.deleteLater()
        if w == SIZES[0][0]:
            for name, dialog in (("no", NoDialog(window)),
                                 ("skip-quiz", SkipQuizDialog(window, None)),
                                 ("decrypt", DecryptDialog(window, "holiday-photos.zip.annoyed")),
                                 ("master-set", MasterKeyDialog(window, None, False)),
                                 ("master-play", play_box(window)),
                                 ("master-choice", MasterChoiceDialog(window, True))):
                dialog.show()
                shot(f"dialog-{name}", dialog)
                dialog.close()
        window.close()
    print(f"saved to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots"))
