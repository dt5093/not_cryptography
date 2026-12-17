"""Six games, random order. Win moves you forward; fail sends you back one."""

from __future__ import annotations

import random

GAME_IDS = ("safecracker", "colorbynumber", "piano", "pleasewait", "minesweeper", "loteria")


class Gauntlet:
    def __init__(self, order: list[str]):
        self.order = order
        self.index = 0

    @property
    def current(self) -> str:
        return self.order[self.index]

    @property
    def done(self) -> bool:
        return self.index >= len(self.order)

    @property
    def progress(self) -> tuple[int, int]:
        return (min(self.index + 1, len(self.order)), len(self.order))

    def win(self) -> None:
        self.index += 1

    def fail(self) -> None:
        self.index = max(0, self.index - 1)


def new_gauntlet(rng: random.Random) -> Gauntlet:
    order = list(GAME_IDS)
    rng.shuffle(order)
    return Gauntlet(order)
