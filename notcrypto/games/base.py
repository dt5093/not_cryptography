"""Shared shell for every mini-game: a header, an optional countdown, and win/lose."""

from __future__ import annotations

from time import monotonic

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Static


def format_seconds(seconds: float) -> str:
    seconds = max(0, int(seconds + 0.999))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class GameScreen(Screen[bool]):
    """Dismisses with True when the game is won, False when it is lost."""

    TITLE = "A Game"
    INSTRUCTIONS = ""
    TIME_LIMIT: float | None = None

    DEFAULT_CSS = """
    GameScreen { background: #1e1b2e; align: center top; }
    #game-header {
        width: 100%; height: 3; content-align: center middle;
        background: #f6b8d1; color: #2a2238; text-style: bold;
    }
    #game-body { width: 100%; height: 1fr; align: center middle; }
    #game-content { width: 100%; height: auto; align: center top; }
    #game-instructions {
        width: 100%; height: auto; color: #c9b8f0; padding: 0 2 1 2; text-align: center;
    }
    """

    def __init__(self, progress_label: str = "", **kwargs) -> None:
        super().__init__(**kwargs)
        self.progress_label = progress_label
        self._finished = False
        self._deadline: float | None = None
        self._pending_result: bool | None = None

    def compose(self) -> ComposeResult:
        yield Static(self._header_text(), id="game-header")
        with Vertical(id="game-body"):
            # Instructions travel with the game, so they stay just above it when centered
            if self.INSTRUCTIONS:
                yield Static(self.INSTRUCTIONS, id="game-instructions")
            with Vertical(id="game-content"):
                yield from self.compose_game()

    def compose_game(self) -> ComposeResult:
        return iter(())

    def on_mount(self) -> None:
        if self.TIME_LIMIT is not None:
            self._deadline = monotonic() + self.TIME_LIMIT
        self.set_interval(0.1, self._tick_clock)

    def time_left(self) -> float | None:
        return None if self._deadline is None else self._deadline - monotonic()

    def _header_text(self) -> str:
        parts = [p for p in (self.progress_label, self.TITLE) if p]
        left = self.time_left()
        if left is not None:
            parts.append(f"⏱ {format_seconds(left)}")
        return "  ·  ".join(parts)

    def _tick_clock(self) -> None:
        now = monotonic()
        covered = self.app.screen is not self
        if covered and self._deadline is not None:
            # Paused while something (the master key box, the too-small notice) is on top
            self._deadline += now - getattr(self, "_last_tick", now)
        self._last_tick = now
        if self._finished or covered:
            return
        self.query_one("#game-header", Static).update(self._header_text())
        left = self.time_left()
        if left is not None and left <= 0:
            self.lose()

    def win(self) -> None:
        self._finish(True)

    def lose(self) -> None:
        self._finish(False)

    def _finish(self, result: bool) -> None:
        if self._finished:
            return
        self._finished = True
        if self.app.screen is self:
            self.dismiss(result)
        else:
            # Something (like the too-small overlay) is on top of us. Wait until it's gone,
            # otherwise dismiss() would pop the wrong screen.
            self._pending_result = result

    def on_screen_resume(self) -> None:
        if self._pending_result is not None:
            result, self._pending_result = self._pending_result, None
            self.dismiss(result)
