"""Color by Number: 800 cells, 10 colors, three of which are basically the same pink."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Button, Static

from notcrypto.games.base import GameScreen

PALETTE: list[str] = [
    "#c9b8f0",  # 0 lavender
    "#ff8fb1",  # 1 pink
    "#ff93b4",  # 2 pink, but different (trust us)
    "#fc8daf",  # 3 pink, but differenter
    "#7ee0c3",  # 4 teal
    "#82e3c6",  # 5 teal, allegedly distinct
    "#ffffff",  # 6 white
    "#2a2238",  # 7 night
    "#ffd166",  # 8 butter
    "#cbb9f2",  # 9 lavender's evil twin
]

_ART = """\
0000000080000900000000000000900008000000
0000000000000011111111111100000000000000
0000000000001112222222222111000000000000
0000000000112222222222222222110000000000
0000000001222222222222222222221000000000
0000000012222222222222222222222100000000
0000000122777777772222777777772210000000
0000000122777777777777777777772210000000
0000000122777766772222776677772210000000
0000000122277777722222277777722210000000
0000000122222222222222222222222210000000
0000000123322222222222222222233210000000
0000000123322222222222227722233210000000
0000000122222227777777772222222210000000
0000000012222222222222222222222100000000
0090000001222222222222222222221000000900
0000000000112222222222222222110000000000
0000800000001111111111111111000000080000
4545454545454545454545454545454545454545
5454545454545454545454545454545454545454"""

TARGET: list[list[int]] = [[int(c) for c in line] for line in _ART.splitlines()]
GRID_W, GRID_H = 40, 20
UNPAINTED = -1


class ColorByNumberModel:
    def __init__(self, target: list[list[int]]) -> None:
        self.target = target
        self.cells = [[UNPAINTED] * len(row) for row in target]

    def paint(self, x: int, y: int, color: int) -> None:
        if 0 <= y < len(self.cells) and 0 <= x < len(self.cells[y]):
            self.cells[y][x] = color

    def wrong_count(self) -> int:
        return sum(
            c != t for row, trow in zip(self.cells, self.target) for c, t in zip(row, trow)
        )

    def is_complete(self) -> bool:
        return self.wrong_count() == 0


def _text_color(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#1e1b2e" if (r * 299 + g * 587 + b * 114) / 1000 > 140 else "#f0eaff"


class PaintGrid(Widget):
    DEFAULT_CSS = f"PaintGrid {{ width: {GRID_W * 2}; height: {GRID_H}; margin: 1 0 0 0; }}"

    def __init__(self, screen_ref: "ColorByNumberScreen", **kwargs) -> None:
        super().__init__(**kwargs)
        self.game = screen_ref
        self._dragging = False

    def render(self) -> Text:
        model = self.game.model
        text = Text()
        for y in range(GRID_H):
            for x in range(GRID_W):
                c = model.cells[y][x]
                label = f"{model.target[y][x]} "
                if c == UNPAINTED:
                    style = Style(color="#8a80a8", bgcolor="#1e1b2e")
                else:
                    style = Style(color=_text_color(PALETTE[c]), bgcolor=PALETTE[c])
                text.append(label, style)
            if y < GRID_H - 1:
                text.append("\n")
        return text

    def _paint_at(self, event: events.MouseEvent) -> None:
        offset = event.get_content_offset(self)
        if offset is None:
            return
        self.game.model.paint(offset.x // 2, offset.y, self.game.selected)
        self.refresh()

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._dragging = True
        self.capture_mouse()
        self._paint_at(event)

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._dragging:
            self._paint_at(event)

    def on_mouse_up(self, event: events.MouseUp) -> None:
        self._dragging = False
        self.release_mouse()


class Swatch(Static):
    DEFAULT_CSS = """
    Swatch { width: 7; height: 3; content-align: center middle; margin: 0 1 0 0; }
    Swatch.selected { border: heavy white; }
    """

    def __init__(self, index: int) -> None:
        super().__init__(str(index), id=f"swatch-{index}")
        self.index = index
        self.styles.background = PALETTE[index]
        self.styles.color = _text_color(PALETTE[index])

    def on_click(self) -> None:
        self.screen.select(self.index)  # type: ignore[attr-defined]


class ColorByNumberScreen(GameScreen):
    TITLE = "Color by Number"
    INSTRUCTIONS = (
        "Pick a color (click a swatch or press 0-9), then click or drag to paint. "
        "Press Done when every cell is correct. Every. Cell."
    )
    TIME_LIMIT = 240

    DEFAULT_CSS = """
    #palette { height: 3; width: auto; margin: 1 0 0 0; }
    #done { margin: 1 0 0 0; }
    """

    selected: reactive[int] = reactive(0)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.model = ColorByNumberModel(TARGET)

    def compose_game(self) -> ComposeResult:
        yield PaintGrid(self, id="grid")
        with Horizontal(id="palette"):
            for i in range(len(PALETTE)):
                yield Swatch(i)
        yield Button("Done", id="done", variant="success")

    def on_mount(self) -> None:
        super().on_mount()
        self.select(0)

    def select(self, index: int) -> None:
        self.selected = index
        for sw in self.query(Swatch):
            sw.set_class(sw.index == index, "selected")

    def on_key(self, event: events.Key) -> None:
        if event.character and event.character.isdigit():
            self.select(int(event.character))
            event.stop()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "done":
            self.win() if self.model.is_complete() else self.lose()
