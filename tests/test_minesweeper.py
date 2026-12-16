import random

from conftest import GameHarness
from notcrypto.games.minesweeper import MinesweeperModel, MinesweeperScreen


def fresh(seed=0, **kw):
    return MinesweeperModel(rng=random.Random(seed), **kw)


def test_exactly_198_mines_and_density():
    m = fresh()
    m.reveal(15, 15)
    assert (m.w, m.h) == (31, 31)
    assert sum(map(sum, m.mines)) == 198
    assert round(198 / (31 * 31), 3) == 0.206


def test_first_click_safe():
    for seed in range(200):
        m = fresh(seed)
        assert m.reveal(seed % 31, (seed * 7) % 31) != "boom"


def test_flood_fill():
    m = MinesweeperModel(w=5, h=5, mines=1, rng=random.Random(0))
    m.reveal(0, 0)
    mx, my = next((x, y) for y in range(5) for x in range(5) if m.mines[y][x])
    revealed = sum(map(sum, m.revealed))
    assert revealed >= 20  # zeros cascade across the whole board except near the mine
    assert not m.revealed[my][mx]


def test_boom():
    m = fresh(1)
    m.reveal(0, 0)
    mx, my = next((x, y) for y in range(31) for x in range(31) if m.mines[y][x])
    assert m.reveal(mx, my) == "boom"


def test_win_when_all_safe_revealed():
    m = MinesweeperModel(w=4, h=4, mines=2, rng=random.Random(3))
    m.reveal(0, 0)
    result = None
    for y in range(4):
        for x in range(4):
            if not m.mines[y][x] and not m.revealed[y][x]:
                result = m.reveal(x, y)
    assert m.won and result == "won"


def test_flag_blocks_reveal():
    m = fresh(2)
    m.reveal(0, 0)
    mx, my = next((x, y) for y in range(31) for x in range(31) if m.mines[y][x])
    m.toggle_flag(mx, my)
    assert m.reveal(mx, my) == "ok"
    m.toggle_flag(mx, my)
    assert m.reveal(mx, my) == "boom"


def test_cell_view():
    m = fresh(4)
    assert m.cell(0, 0) == "hidden"
    m.toggle_flag(0, 0)
    assert m.cell(0, 0) == "flag"


async def test_click_mine_loses():
    app = GameHarness(lambda: MinesweeperScreen(rng=random.Random(5), boom_delay=0))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.click("#board", offset=(15 * 3 + 1, 15))
        m = app.screen.model
        mx, my = next((x, y) for y in range(31) for x in range(31)
                      if m.mines[y][x] and not m.flagged[y][x])
        await pilot.click("#board", offset=(mx * 3 + 1, my))
        await pilot.pause(0.2)
    assert app.result is False


async def test_right_click_flags():
    app = GameHarness(lambda: MinesweeperScreen(rng=random.Random(5)))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.click("#board", offset=(3 * 3 + 1, 2), button=3)
        assert app.screen.model.flagged[2][3]
