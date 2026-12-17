import random

from notcrypto.games.colorbynumber import (
    PALETTE,
    PICTURES,
    TARGET,
    ColorByNumberModel,
)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def test_target_dimensions():
    assert len(TARGET) == 20
    assert all(len(row) == 40 for row in TARGET)
    assert all(0 <= c < 10 for row in TARGET for c in row)
    assert {c for row in TARGET for c in row} == set(range(10))  # every color used


def test_palette_has_near_identical_shades():
    assert len(PALETTE) == 10
    close = 0
    for i in range(10):
        for j in range(i + 1, 10):
            d = sum((a - b) ** 2 for a, b in zip(_rgb(PALETTE[i]), _rgb(PALETTE[j]))) ** 0.5
            close += d < 12
    assert close >= 3


def test_complete_only_when_all_correct():
    m = ColorByNumberModel(TARGET)
    assert not m.is_complete()
    for y, row in enumerate(TARGET):
        for x, c in enumerate(row):
            m.paint(x, y, c)
    assert m.is_complete() and m.wrong_count() == 0


def test_one_wrong_cell_not_complete():
    m = ColorByNumberModel(TARGET)
    for y, row in enumerate(TARGET):
        for x, c in enumerate(row):
            m.paint(x, y, c)
    m.paint(5, 5, (TARGET[5][5] + 1) % 10)
    assert not m.is_complete() and m.wrong_count() == 1


def test_paint_out_of_bounds_ignored():
    m = ColorByNumberModel(TARGET)
    m.paint(-1, 0, 3)
    m.paint(40, 0, 3)
    m.paint(0, 20, 3)




# Near-identical shades: the three pinks, the two teals, lavender and its evil twin.
TWINS = {frozenset(p) for p in [(1, 2), (1, 3), (2, 3), (4, 5), (0, 9)]}


def test_five_pictures_all_valid():
    assert list(PICTURES) == ["mascot", "padlock", "floppy", "safe", "ghost"]
    assert PICTURES["mascot"] == TARGET
    for name, grid in PICTURES.items():
        assert len(grid) == 20 and all(len(r) == 40 for r in grid), name
        assert all(0 <= c < 10 for r in grid for c in r), name


def test_pictures_are_all_different():
    grids = [tuple(map(tuple, g)) for g in PICTURES.values()]
    assert len(set(grids)) == 5


def test_every_picture_puts_twin_shades_side_by_side():
    for name, g in PICTURES.items():
        pairs = {frozenset((g[y][x], g[y][x + 1])) for y in range(20) for x in range(39)}
        pairs |= {frozenset((g[y][x], g[y + 1][x])) for y in range(19) for x in range(40)}
        assert len(pairs & TWINS) >= 2, name
