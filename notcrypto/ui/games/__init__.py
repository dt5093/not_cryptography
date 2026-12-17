"""The five games as Qt widgets, by gauntlet id."""

from __future__ import annotations

from notcrypto.ui.games.base import GameWidget

GAME_WIDGETS: dict[str, type[GameWidget]] = {}

from notcrypto.ui.games.minesweeper import MinesweeperWidget  # noqa: E402

GAME_WIDGETS["minesweeper"] = MinesweeperWidget

from notcrypto.ui.games.piano import PianoWidget  # noqa: E402

GAME_WIDGETS["piano"] = PianoWidget

from notcrypto.ui.games.pleasewait import PleaseWaitWidget  # noqa: E402

GAME_WIDGETS["pleasewait"] = PleaseWaitWidget

from notcrypto.ui.games.runaway import RunawayWidget  # noqa: E402

GAME_WIDGETS["runaway"] = RunawayWidget

from notcrypto.ui.games.colorbynumber import ColorByNumberWidget  # noqa: E402

GAME_WIDGETS["colorbynumber"] = ColorByNumberWidget

from notcrypto.ui.games.safecracker import SafeCrackerWidget  # noqa: E402

GAME_WIDGETS["safecracker"] = SafeCrackerWidget
