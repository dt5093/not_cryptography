"""Minesweeper, Google rules: 18x14 (Google's Medium board) with 50 mines (~20%, Hard density)."""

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
HIDDEN = ("#7a6db5", "#6c5fa6")    # raised lavender tiles, Google-style checkerboard
OPENED = ("#2a2440", "#241f38")    # dug-out squares


class Board(Widget):
    def __init__(self, game: "MinesweeperScreen", **kwargs) -> None:
        super().__init__(**kwargs)
        self.game = game
        self.tile = 1
        self.set_tile(1)

    def set_tile(self, tile: int) -> None:
        m = self.game.model
        self.tile = max(1, tile)
        self.styles.width = m.w * 2 * self.tile
        self.styles.height = m.h * self.tile
        self.refresh()

    def _face(self, x: int, y: int) -> tuple[str, str]:
        """The symbol and style for one square."""
        m = self.game.model
        c = m.cell(x, y)
        odd = (x + y) % 2
        if c == "hidden":
            return " ", f"on {HIDDEN[odd]}"
        if c == "flag":
            return "⚑", f"bold #ff4d6d on {HIDDEN[odd]}"
        if c == "mine":
            bg = "#ff4d6d" if m.exploded == (x, y) else OPENED[odd]
            return "✹", f"bold #ffd166 on {bg}"
        if c == "0":
            return " ", f"on {OPENED[odd]}"
        return c, f"bold {NUMBER_COLORS[int(c)]} on {OPENED[odd]}"

    def render(self) -> Text:
        m, t = self.game.model, self.tile
        width = 2 * t
        mid_row, mid_col = t // 2, (width - 1) // 2
        text = Text()
        for y in range(m.h):
            faces = [self._face(x, y) for x in range(m.w)]
            for row in range(t):
                for symbol, style in faces:
                    if row == mid_row:
                        text.append(" " * mid_col + symbol + " " * (width - mid_col - 1), style)
                    else:
                        text.append(" " * width, style)
                if not (y == m.h - 1 and row == t - 1):
                    text.append("\n")
        return text

    def on_mouse_down(self, event: events.MouseDown) -> None:
        offset = event.get_content_offset(self)
        if offset is None:
            return
        x, y = offset.x // (2 * self.tile), offset.y // self.tile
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
    INSTRUCTIONS = ("Left-click to dig, right-click to flag. Click a number that has enough "
                    "flags around it to dig the rest. 50 mines. One wrong move and you're out.")

    DEFAULT_CSS = """
    #mine-counter { width: auto; height: 1; color: #ffd166; }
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
        self.fit_board(self.app.size)

    def on_resize(self, event: events.Resize) -> None:
        self.fit_board(event.size)

    # Rows used above the board: header (3), instructions (up to 3 plus a gap), counter (1),
    # and a little breathing room.
    CHROME_ROWS = 10

    def fit_board(self, size) -> None:
        m = self.model
        by_height = (size.height - self.CHROME_ROWS) // m.h
        by_width = (size.width - 4) // (2 * m.w)
        self.query_one(Board).set_tile(min(by_height, by_width))

    def update_counter(self) -> None:
        self.query_one("#mine-counter", Static).update(f"💣 {self.model.mines_left} mines left")

    def handle_result(self, result: str) -> None:
        if result == "won":
            self.win()
        elif result == "boom":
            if self.boom_delay > 0:
                self.set_timer(self.boom_delay, self.lose)
            else:
                self.lose()
