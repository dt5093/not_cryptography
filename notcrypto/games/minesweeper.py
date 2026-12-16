"""Minesweeper: 31x31, 198 mines (20.6%). Expert density, twice the mines, zero mercy."""

from __future__ import annotations

import random
from typing import Literal

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from notcrypto.games.base import GameScreen

RevealResult = Literal["ok", "boom", "won"]
NUMBER_COLORS = {1: "#6fa8ff", 2: "#7ee0c3", 3: "#ff6b6b", 4: "#b48cff",
                 5: "#ff9f43", 6: "#48dbfb", 7: "#f0eaff", 8: "#a0a0a0"}


class MinesweeperModel:
    def __init__(self, w: int = 31, h: int = 31, mines: int = 198,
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
        cells = [(x, y) for y in range(self.h) for x in range(self.w) if (x, y) != (safe_x, safe_y)]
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

    def reveal(self, x: int, y: int) -> RevealResult:
        if self.exploded or self.flagged[y][x] or self.revealed[y][x]:
            return "won" if self.won else "ok"
        if not self.placed:
            self._place(x, y)
        if self.mines[y][x]:
            self.exploded = (x, y)
            return "boom"
        stack = [(x, y)]
        while stack:
            cx, cy = stack.pop()
            if self.revealed[cy][cx] or self.flagged[cy][cx]:
                continue
            self.revealed[cy][cx] = True
            if self.count(cx, cy) == 0:
                stack.extend(n for n in self._neighbors(cx, cy) if not self.revealed[n[1]][n[0]])
        return "won" if self.won else "ok"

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


class Board(Widget):
    def __init__(self, game: "MinesweeperScreen", **kwargs) -> None:
        super().__init__(**kwargs)
        self.game = game
        m = game.model
        self.styles.width = m.w * 3
        self.styles.height = m.h

    def render(self) -> Text:
        m = self.game.model
        text = Text()
        for y in range(m.h):
            for x in range(m.w):
                c = m.cell(x, y)
                shade = "#3a3358" if (x + y) % 2 else "#433b66"
                if c == "hidden":
                    text.append(" ■ ", f"#8a80a8 on {shade}")
                elif c == "flag":
                    text.append(" ⚑ ", f"bold #ff6b6b on {shade}")
                elif c == "mine":
                    bg = "#ff6b6b" if m.exploded == (x, y) else "#1e1b2e"
                    text.append(" ✹ ", f"bold #ffd166 on {bg}")
                elif c == "0":
                    text.append("   ", "on #1e1b2e")
                else:
                    text.append(f" {c} ", f"bold {NUMBER_COLORS[int(c)]} on #1e1b2e")
            if y < m.h - 1:
                text.append("\n")
        return text

    def on_mouse_down(self, event: events.MouseDown) -> None:
        offset = event.get_content_offset(self)
        if offset is None:
            return
        x, y = offset.x // 3, offset.y
        m = self.game.model
        if not (0 <= x < m.w and 0 <= y < m.h):
            return
        if event.button == 3:
            m.toggle_flag(x, y)
        elif event.button == 1:
            self.game.handle_result(m.reveal(x, y))
        self.refresh()
        self.game.update_counter()


class MinesweeperScreen(GameScreen):
    TITLE = "Minesweeper"
    INSTRUCTIONS = "Left-click to reveal, right-click to flag. 198 mines. One touch and you're out."

    DEFAULT_CSS = """
    #mine-counter { width: 93; height: 1; color: #ffd166; margin: 1 0 0 0; }
    """

    def __init__(self, rng: random.Random | None = None, boom_delay: float = 2.0,
                 **kwargs) -> None:
        super().__init__(**kwargs)
        self.model = MinesweeperModel(rng=rng)
        self.boom_delay = boom_delay

    def compose_game(self) -> ComposeResult:
        yield Static("", id="mine-counter")
        yield Board(self, id="board")

    def on_mount(self) -> None:
        super().on_mount()
        self.update_counter()

    def update_counter(self) -> None:
        flags = sum(map(sum, self.model.flagged))
        self.query_one("#mine-counter", Static).update(f"Mines: 198   Flags: {flags}")

    def handle_result(self, result: str) -> None:
        if result == "won":
            self.win()
        elif result == "boom":
            if self.boom_delay > 0:
                self.set_timer(self.boom_delay, self.lose)
            else:
                self.lose()
