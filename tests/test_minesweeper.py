import random

from conftest import GameHarness
from notcrypto.games.minesweeper import MinesweeperModel, MinesweeperScreen


def fresh(seed=0, **kw):
    return MinesweeperModel(rng=random.Random(seed), **kw)


def test_50_mines_on_googles_medium_board():
    m = fresh()
    m.reveal(9, 7)
    assert (m.w, m.h) == (18, 14)
    assert sum(map(sum, m.mines)) == 50
    assert 0.19 < 50 / (18 * 14) < 0.21  # still about as dense as Google's Hard


def test_first_click_safe():
    for seed in range(200):
        m = fresh(seed)
        assert m.reveal(seed % 18, (seed * 7) % 14) != "boom"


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
    mx, my = next((x, y) for y in range(m.h) for x in range(m.w) if m.mines[y][x])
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
    mx, my = next((x, y) for y in range(m.h) for x in range(m.w) if m.mines[y][x])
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
        board = app.screen.query_one("#board")
        t = board.tile
        await pilot.click("#board", offset=(9 * 2 * t, 7 * t))
        m = app.screen.model
        mx, my = next((x, y) for y in range(m.h) for x in range(m.w)
                      if m.mines[y][x] and not m.flagged[y][x])
        await pilot.click("#board", offset=(mx * 2 * t, my * t))
        await pilot.pause(0.2)
    assert app.result is False


async def test_right_click_flags():
    app = GameHarness(lambda: MinesweeperScreen(rng=random.Random(5)))
    async with app.run_test(size=(100, 45)) as pilot:
        t = app.screen.query_one("#board").tile
        await pilot.click("#board", offset=(3 * 2 * t + 1, 2 * t + 1), button=3)
        assert app.screen.model.flagged[2][3]


# --- Google rules -----------------------------------------------------------

def rigged(mines, w=5, h=5):
    """A small board with mines exactly where we say."""
    m = MinesweeperModel(w=w, h=h, mines=len(mines), rng=random.Random(0))
    for x, y in mines:
        m.mines[y][x] = True
    m.placed = True
    return m


def test_first_click_always_opens_an_empty_patch():
    for seed in range(200):
        m = fresh(seed)
        x, y = seed % 18, (seed * 7) % 14  # includes corners and edges
        m.reveal(x, y)
        assert m.count(x, y) == 0, seed
        assert not any(m.mines[ny][nx] for nx, ny in m._neighbors(x, y))
        assert sum(map(sum, m.revealed)) > 1  # a patch, not one square
        assert sum(map(sum, m.mines)) == 50


def test_mines_left_counts_down_with_flags():
    m = fresh()
    m.reveal(9, 7)
    assert m.mines_left == 50
    hidden = [(x, y) for y in range(m.h) for x in range(m.w) if not m.revealed[y][x]]
    m.toggle_flag(*hidden[0])
    m.toggle_flag(*hidden[1])
    assert m.mines_left == 48
    m.toggle_flag(*hidden[1])
    assert m.mines_left == 49


def test_clicking_number_with_enough_flags_opens_neighbors():
    m = rigged([(0, 0)])
    m.revealed[1][1] = True          # shows "1"
    m.toggle_flag(0, 0)
    assert m.reveal(1, 1) == "won"   # chord opens everything left
    assert m.revealed[2][2] and m.revealed[0][1]


def test_clicking_number_without_enough_flags_does_nothing():
    m = rigged([(0, 0), (4, 4)])
    m.revealed[1][1] = True
    assert m.reveal(1, 1) == "ok"
    assert sum(map(sum, m.revealed)) == 1


def test_clicking_number_with_a_wrong_flag_explodes():
    m = rigged([(0, 0), (4, 4)])
    m.revealed[1][1] = True
    m.toggle_flag(2, 2)              # wrong square
    assert m.reveal(1, 1) == "boom"
    assert m.exploded == (0, 0)


async def test_counter_shows_mines_left():
    screen = MinesweeperScreen(rng=random.Random(1), boom_delay=0)
    app = GameHarness(lambda: screen)
    async with app.run_test(size=(120, 50)) as pilot:
        await pilot.pause()
        text = str(screen.query_one("#mine-counter").content)
        assert "50" in text and "left" in text.lower() and "Flags" not in text


async def test_tiles_grow_to_fill_big_windows():
    sizes = {}
    for size in ((100, 45), (200, 62)):
        app = GameHarness(lambda: MinesweeperScreen(rng=random.Random(1)))
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            board = app.screen.query_one("#board")
            sizes[size] = board.tile
            # the board fits on screen, with the header, instructions and counter above it
            assert board.region.bottom <= size[1] and board.region.right <= size[0]
            assert board.region.width == 18 * 2 * board.tile
            assert board.region.height == 14 * board.tile
    assert sizes[(100, 45)] >= 2 and sizes[(200, 62)] > sizes[(100, 45)]
