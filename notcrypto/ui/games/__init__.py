"""The five games as Qt widgets, by gauntlet id."""

from __future__ import annotations

from notcrypto.ui.games.base import GameWidget

GAME_WIDGETS: dict[str, type[GameWidget]] = {}
