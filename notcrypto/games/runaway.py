"""Runaway Button: click DECRYPT. It teleports whenever the mouse gets close. Forever."""

from __future__ import annotations

import random

from textual import events
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from notcrypto.games.base import GameScreen

FLEE_RADIUS = 3
ARENA_W, ARENA_H = 80, 24


class RunawayModel:
    def __init__(self, arena_w: int, arena_h: int, btn_w: int = 12, btn_h: int = 3,
                 rng: random.Random | None = None) -> None:
        self.arena_w, self.arena_h = arena_w, arena_h
        self.btn_w, self.btn_h = btn_w, btn_h
        self.rng = rng or random.Random()
        self.x = (arena_w - btn_w) // 2
        self.y = (arena_h - btn_h) // 2

    def _distance(self, mx: int, my: int, x: int, y: int) -> int:
        dx = max(x - mx, 0, mx - (x + self.btn_w - 1))
        dy = max(y - my, 0, my - (y + self.btn_h - 1))
        return max(dx, dy)

    def near(self, mx: int, my: int) -> bool:
        return self._distance(mx, my, self.x, self.y) <= FLEE_RADIUS

    def hit(self, mx: int, my: int) -> bool:
        return self._distance(mx, my, self.x, self.y) == 0

    def flee(self, mx: int, my: int) -> None:
        """Teleport somewhere the mouse is not near. No cooldown, no slowing down."""
        old = (self.x, self.y)
        while True:
            x = self.rng.randint(0, self.arena_w - self.btn_w)
            y = self.rng.randint(0, self.arena_h - self.btn_h)
            if (x, y) != old and self._distance(mx, my, x, y) > FLEE_RADIUS:
                self.x, self.y = x, y
                return


class RunButton(Static):
    can_focus = False
    DEFAULT_CSS = """
    RunButton {
        width: 12; height: 3; content-align: center middle;
        background: #7ee0c3; color: #1e1b2e; text-style: bold;
    }
    """


class Arena(Widget):
    DEFAULT_CSS = f"""
    Arena {{ width: {ARENA_W}; height: {ARENA_H}; background: #2a2440; margin: 1 0; }}
    """


class RunawayScreen(GameScreen):
    TITLE = "Runaway Button"
    INSTRUCTIONS = "Click DECRYPT. That's it. That's the whole game."
    TIME_LIMIT = 30

    def __init__(self, rng: random.Random | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.model = RunawayModel(ARENA_W, ARENA_H, rng=rng)

    def compose_game(self) -> ComposeResult:
        with Arena(id="arena"):
            yield RunButton("DECRYPT", id="run-button")

    def on_mount(self) -> None:
        super().on_mount()
        self._place()

    def _place(self) -> None:
        self.query_one("#run-button").styles.offset = (self.model.x, self.model.y)

    def _arena_coords(self, event: events.MouseEvent) -> tuple[int, int] | None:
        region = self.query_one("#arena").content_region
        mx, my = event.screen_x - region.x, event.screen_y - region.y
        if 0 <= mx < ARENA_W and 0 <= my < ARENA_H:
            return mx, my
        return None

    def on_mouse_move(self, event: events.MouseMove) -> None:
        pos = self._arena_coords(event)
        if pos and self.model.near(*pos):
            self.model.flee(*pos)
            self._place()

    def on_mouse_down(self, event: events.MouseDown) -> None:
        pos = self._arena_coords(event)
        if pos and self.model.hit(*pos):
            self.win()
