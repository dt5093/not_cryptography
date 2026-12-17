"""Minesweeper, Google rules: 18x14 (Google's Medium board) with 50 mines (~20%, Hard density)."""

from __future__ import annotations

import random
from typing import Literal


RevealResult = Literal["ok", "boom", "won"]
NUMBER_COLORS = {1: "#6fa8ff", 2: "#7ee0c3", 3: "#ff6b6b", 4: "#b48cff",
                 5: "#ff9f43", 6: "#48dbfb", 7: "#f0eaff", 8: "#a0a0a0"}


class MinesweeperModel:
    def __init__(self, w: int = 18, h: int = 14, mines: int = 50,
                 rng: random.Random | None = None) -> None:
        self.w, self.h, self.mine_count = w, h, mines
        self.rng = rng or random.Random()
        self.mines = [[False] * w for _ in range(h)]
        self.revealed = [[False] * w for _ in range(h)]
        self.flagged = [[False] * w for _ in range(h)]
        self.placed = False
        self.exploded: tuple[int, int] | None = None

    def _neighbors(self, x: int, y: int):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if (dx or dy) and 0 <= nx < self.w and 0 <= ny < self.h:
                    yield nx, ny

    def _place(self, safe_x: int, safe_y: int) -> None:
        # Google rules: the first click and everything touching it is mine-free,
        # so the first click always opens a patch.
        safe = {(safe_x, safe_y), *self._neighbors(safe_x, safe_y)}
        cells = [(x, y) for y in range(self.h) for x in range(self.w) if (x, y) not in safe]
        for x, y in self.rng.sample(cells, self.mine_count):
            self.mines[y][x] = True
        self.placed = True

    def count(self, x: int, y: int) -> int:
        return sum(self.mines[ny][nx] for nx, ny in self._neighbors(x, y))

    @property
    def won(self) -> bool:
        return self.placed and self.exploded is None and all(
            self.revealed[y][x] or self.mines[y][x] for y in range(self.h) for x in range(self.w)
        )

    @property
    def mines_left(self) -> int:
        return self.mine_count - sum(map(sum, self.flagged))

    def reveal(self, x: int, y: int) -> RevealResult:
        """Open a square. Clicking an open number with that many flags around it
        opens the rest of its neighbors (a wrong flag means you hit a mine)."""
        if self.exploded or self.flagged[y][x]:
            return "won" if self.won else "ok"
        if self.revealed[y][x]:
            return self._chord(x, y)
        if not self.placed:
            self._place(x, y)
        if not self._open(x, y):
            return "boom"
        return "won" if self.won else "ok"

    def _chord(self, x: int, y: int) -> RevealResult:
        around = list(self._neighbors(x, y))
        flags = sum(self.flagged[ny][nx] for nx, ny in around)
        if flags == 0 or flags != self.count(x, y):
            return "won" if self.won else "ok"
        for nx, ny in around:
            if not self.flagged[ny][nx] and not self.revealed[ny][nx] and not self._open(nx, ny):
                return "boom"
        return "won" if self.won else "ok"

    def _open(self, x: int, y: int) -> bool:
        """Open a square (flood-filling empty areas). False if it was a mine."""
        if self.mines[y][x]:
            self.exploded = (x, y)
            return False
        stack = [(x, y)]
        while stack:
            cx, cy = stack.pop()
            if self.revealed[cy][cx] or self.flagged[cy][cx]:
                continue
            self.revealed[cy][cx] = True
            if self.count(cx, cy) == 0:
                stack.extend(n for n in self._neighbors(cx, cy) if not self.revealed[n[1]][n[0]])
        return True

    def toggle_flag(self, x: int, y: int) -> None:
        if not self.revealed[y][x]:
            self.flagged[y][x] = not self.flagged[y][x]

    def cell(self, x: int, y: int) -> str:
        """One of: hidden, flag, mine, or the neighbor count as a string."""
        if self.flagged[y][x]:
            return "flag"
        if self.exploded and self.mines[y][x]:
            return "mine"
        if not self.revealed[y][x]:
            return "hidden"
        return str(self.count(x, y))


# Terminal character cells are about twice as tall as they are wide, so a tile that is
# 2*t characters wide and t rows tall comes out square. t grows with the window.
