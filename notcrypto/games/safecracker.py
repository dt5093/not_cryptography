"""Safe Cracker: three numbers on a 0-99 dial, turned Right, Left, Right.

The dial clicks when it lands on the number you're after. Reverse right there to lock it in.
Go one notch past it (or reverse anywhere else) and you slip back to the first number,
same combination.
"""

from __future__ import annotations

import random

DIAL = 100
DIRECTIONS = (+1, -1, +1)  # +1 = Right (numbers go up), -1 = Left


class SafeModel:
    def __init__(self, rng: random.Random | None = None,
                 combo: tuple[int, int, int] | None = None) -> None:
        if combo is None:
            rng = rng or random.Random()
            # The first number is never 0, so a fresh dial isn't already sitting on it.
            combo = (rng.randint(1, DIAL - 1), rng.randint(0, DIAL - 1), rng.randint(0, DIAL - 1))
        self.combo = combo
        self.position = 0
        self.step = 0  # how many numbers are locked in; 3 = open

    @property
    def opened(self) -> bool:
        return self.step >= len(self.combo)

    @property
    def direction(self) -> int:
        return DIRECTIONS[min(self.step, len(DIRECTIONS) - 1)]

    def notches_to_go(self) -> int:
        """How many notches, turning the right way, until the number you're after."""
        if self.opened:
            return 0
        return ((self.combo[self.step] - self.position) * self.direction) % DIAL

    def _slip(self) -> str:
        self.position, self.step = 0, 0
        return "slip"

    def _move(self, delta: int) -> str:
        self.position = (self.position + delta) % DIAL
        return "click" if self.position == self.combo[self.step] else "move"

    def turn(self, delta: int) -> str:
        """One notch. Returns "move", "click", "locked", "slip" or "open"."""
        if self.opened:
            return "open"
        on_it = self.position == self.combo[self.step]
        if delta == self.direction:
            return self._slip() if on_it else self._move(delta)
        if not on_it:
            return self._slip()
        self.step += 1
        if self.opened:
            return "open"
        result = self._move(delta)
        return "click" if result == "click" else "locked"
