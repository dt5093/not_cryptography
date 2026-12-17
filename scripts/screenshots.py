"""Save a picture of every NC101 page and game, drawn offscreen, at two window sizes.

    python scripts/screenshots.py OUTPUT_FOLDER
"""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NOTCRYPTO_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from notcrypto.app import make_app  # noqa: E402
from notcrypto.ui.games import GAME_WIDGETS  # noqa: E402
from notcrypto.ui.window import MainWindow  # noqa: E402

SIZES = [(1100, 800), (900, 680)]


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    app = make_app()
    for w, h in SIZES:
        window = MainWindow(rng=random.Random(1), fast=True)
        window.resize(w, h)
        window.show()
        for name in ("terms", "download", "home", "lock", "unlock"):
            window.show_page(name)
            app.processEvents()
            window.grab().save(str(out / f"page-{name}-{w}.png"))
        gauntlet = window.page("gauntlet")
        for game_id, cls in GAME_WIDGETS.items():
            kw = {"rng": random.Random(1)} if game_id in ("minesweeper", "safecracker", "colorbynumber") else {}
            if game_id == "piano":
                kw = {"rng": random.Random(1), "boot_seconds": 0}
            game = cls(progress_label="Game 3/5", **kw)
            gauntlet.inner.addWidget(game)
            gauntlet.inner.setCurrentWidget(game)
            window.show_page("gauntlet")
            app.processEvents()
            if game_id == "minesweeper":
                game.handle_result(game.model.reveal(9, 7))
                game.update_counter()
                app.processEvents()
            window.grab().save(str(out / f"game-{game_id}-{w}.png"))
            gauntlet.inner.removeWidget(game)
            game.deleteLater()
        window.close()
    print(f"saved to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots"))
