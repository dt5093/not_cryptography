"""Color by Number: 800 cells, 10 colors, three of which are basically the same pink."""

from __future__ import annotations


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
