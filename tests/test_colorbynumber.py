import random

from conftest import GameHarness
from notcrypto.games.colorbynumber import (
    PALETTE,
    TARGET,
    ColorByNumberModel,
    ColorByNumberScreen,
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


async def test_done_with_blank_grid_loses():
    app = GameHarness(lambda: ColorByNumberScreen())
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.click("#done")
        await pilot.pause()
    assert app.result is False


async def test_done_when_complete_wins():
    app = GameHarness(lambda: ColorByNumberScreen())
    async with app.run_test(size=(100, 45)) as pilot:
        m = app.screen.model
        for y, row in enumerate(TARGET):
            for x, c in enumerate(row):
                m.paint(x, y, c)
        await pilot.click("#done")
        await pilot.pause()
    assert app.result is True


async def test_click_paints_selected_color():
    app = GameHarness(lambda: ColorByNumberScreen())
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.press("7")
        await pilot.click("#grid", offset=(4, 2))  # cell (2, 2)
        await pilot.pause()
        assert app.screen.model.cells[2][2] == 7
