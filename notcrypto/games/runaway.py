"""Runaway Button: click DECRYPT. It teleports whenever the mouse gets close.

After each teleport it is dizzy for DIZZY_SECONDS and can't teleport again: catch it then.
"""

from __future__ import annotations

import random


FLEE_RADIUS = 3
DIZZY_SECONDS = 0.8
ARENA_W, ARENA_H = 80, 24


class RunawayModel:
    def __init__(self, arena_w: int, arena_h: int, btn_w: int = 12, btn_h: int = 3,
                 rng: random.Random | None = None) -> None:
        self.arena_w, self.arena_h = arena_w, arena_h
        self.btn_w, self.btn_h = btn_w, btn_h
        self.rng = rng or random.Random()
        self.x = (arena_w - btn_w) // 2
        self.y = (arena_h - btn_h) // 2
        self.last_flee: float | None = None

    def _distance(self, mx: int, my: int, x: int, y: int) -> int:
        dx = max(x - mx, 0, mx - (x + self.btn_w - 1))
        dy = max(y - my, 0, my - (y + self.btn_h - 1))
        return max(dx, dy)

    def near(self, mx: int, my: int) -> bool:
        return self._distance(mx, my, self.x, self.y) <= FLEE_RADIUS

    def hit(self, mx: int, my: int) -> bool:
        return self._distance(mx, my, self.x, self.y) == 0

    def dizzy(self, now: float) -> bool:
        """True for DIZZY_SECONDS after a teleport: it can't run again yet."""
        return self.last_flee is not None and now - self.last_flee < DIZZY_SECONDS

    def flee(self, mx: int, my: int, now: float | None = None) -> None:
        """Teleport somewhere the mouse is not near. `now` starts the dizzy spell."""
        self.last_flee = now
        old = (self.x, self.y)
        while True:
            x = self.rng.randint(0, self.arena_w - self.btn_w)
            y = self.rng.randint(0, self.arena_h - self.btn_h)
            if (x, y) != old and self._distance(mx, my, x, y) > FLEE_RADIUS:
                self.x, self.y = x, y
                return
