"""Please Wait: wait an hour, or drag the needle to FINISH. Gently. Very gently."""

from __future__ import annotations

from time import monotonic

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from notcrypto.games.base import GameScreen, format_seconds

TRACK_W = 76
SLIP_DROP = 0.1


class NeedleModel:
    def __init__(self, total: float = 3600, max_drag_speed: float = 0.08,
                 slip_rate: float = 0.25) -> None:
        self.total = total
        self.max_drag_speed = max_drag_speed
        self.slip_rate = slip_rate
        self.elapsed = 0.0
        self.pos = 0.0
        self.held = False

    @property
    def floor(self) -> float:
        return min(1.0, self.elapsed / self.total)

    @property
    def finished(self) -> bool:
        return self.pos >= 1.0

    def tick(self, dt: float) -> None:
        self.elapsed += dt
        if not self.held:
            self.pos -= self.slip_rate * dt
        self.pos = max(self.pos, self.floor)

    def grab(self) -> None:
        self.held = True

    def release(self) -> None:
        self.held = False

    def drag_to(self, frac: float, dt: float) -> None:
        if not self.held:
            return
        frac = min(1.0, max(0.0, frac))
        delta = frac - self.pos
        if delta > 0 and (dt <= 0 or delta / dt > self.max_drag_speed):
            self.held = False
            self.pos = max(self.floor, self.pos - SLIP_DROP)
            return
        self.pos = max(frac, self.floor)


class Track(Widget):
    DEFAULT_CSS = f"Track {{ width: {TRACK_W}; height: 3; margin: 1 0; }}"

    def __init__(self, game: "PleaseWaitScreen", **kwargs) -> None:
        super().__init__(**kwargs)
        self.game = game

    def needle_col(self) -> int:
        return round(self.game.model.pos * (TRACK_W - 1))

    def render(self) -> Text:
        col = self.needle_col()
        held = self.game.model.held
        text = Text()
        text.append("START" + " " * (TRACK_W - 11) + "FINISH\n", "#c9b8f0")
        for x in range(TRACK_W):
            if x == col:
                text.append("█", "bold #ffd166" if held else "bold #f6b8d1")
            elif x < col:
                text.append("━", "#7ee0c3")
            else:
                text.append("─", "#4a4266")
        text.append("\n" + " " * col + "▲", "#ffd166")
        return text

    def _frac(self, event: events.MouseEvent) -> float | None:
        offset = event.get_content_offset_capture(self)
        return offset.x / (TRACK_W - 1)

    def on_mouse_down(self, event: events.MouseDown) -> None:
        offset = event.get_content_offset_capture(self)
        if abs(offset.x - self.needle_col()) <= 1:
            self.game.model.grab()
            self.game.last_drag = monotonic()
            self.capture_mouse()
            self.refresh()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        model = self.game.model
        if not model.held:
            return
        now = monotonic()
        model.drag_to(self._frac(event), now - self.game.last_drag)
        self.game.last_drag = now
        if model.finished:
            self.release_mouse()
            self.game.win()
            return
        if not model.held:
            self.release_mouse()
            self.game.flash("The needle slipped. Too fast. Patience is a virtue (allegedly).")
        self.refresh()

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if self.game.model.held:
            self.game.model.release()
            self.release_mouse()
            self.refresh()


class PleaseWaitScreen(GameScreen):
    TITLE = "Please Wait"
    INSTRUCTIONS = ("Please wait while we decrypt. Or grab the needle and drag it to FINISH. "
                    "Slowly. It's heavy, and it slips if you rush or let go.")

    DEFAULT_CSS = """
    #wait-label { width: 80; height: 3; content-align: center middle; color: #f6b8d1; text-style: bold; margin: 2 0 0 0; }
    #countdown { width: 80; height: 3; content-align: center middle; color: #ffd166; text-style: bold; }
    #flash { width: 80; height: 2; text-align: center; color: #ff8fb1; }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.model = NeedleModel()
        self.last_drag = monotonic()
        self._last_tick = monotonic()

    def compose_game(self) -> ComposeResult:
        yield Static("⏳ Please wait while we decrypt ⏳", id="wait-label")
        yield Static("", id="countdown")
        yield Track(self, id="track")
        yield Static("", id="flash")

    def on_mount(self) -> None:
        super().on_mount()
        self._last_tick = monotonic()
        self.set_interval(0.1, self._tick)
        self._tick()

    def flash(self, message: str) -> None:
        self.query_one("#flash", Static).update(message)
        self.set_timer(3, self._clear_flash)

    def _clear_flash(self) -> None:
        if self.is_mounted and not self._finished:
            self.query_one("#flash", Static).update("")

    def _tick(self) -> None:
        if self._finished:
            return
        if self.model.finished:
            self.win()
            return
        now = monotonic()
        self.model.tick(now - self._last_tick)
        self._last_tick = now
        remaining = self.model.total * (1 - self.model.pos)
        self.query_one("#countdown", Static).update(
            f"Time remaining: {format_seconds(remaining)}   ({self.model.pos * 100:.1f}%)")
        self.query_one("#track", Track).refresh()
        if self.model.finished:
            self.win()
