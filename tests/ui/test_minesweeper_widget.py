import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.minesweeper import MinesweeperWidget


def make(qtbot, size=(1100, 800), **kw):
    kw.setdefault("rng", random.Random(5))
    w = MinesweeperWidget(progress_label="Game 1/5", **kw)
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    return w


def click(qtbot, w, x, y, button=Qt.LeftButton, mods=Qt.NoModifier):
    qtbot.mouseClick(w.board, button, mods, w.board.cell_rect(x, y).center())


def test_registered():
    assert GAME_WIDGETS["minesweeper"] is MinesweeperWidget


def test_click_mine_loses(qtbot):
    w = make(qtbot, boom_delay=0)
    click(qtbot, w, 9, 7)
    m = w.model
    mx, my = next((x, y) for y in range(m.h) for x in range(m.w) if m.mines[y][x])
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        click(qtbot, w, mx, my)
    assert sig.args == [False]


def test_first_click_opens_a_patch(qtbot):
    w = make(qtbot)
    click(qtbot, w, 9, 7)
    assert sum(map(sum, w.model.revealed)) > 1


def test_right_click_flags(qtbot):
    w = make(qtbot)
    click(qtbot, w, 3, 2, Qt.RightButton)
    assert w.model.flagged[2][3]


def test_control_click_flags(qtbot):
    w = make(qtbot)
    click(qtbot, w, 3, 2, Qt.LeftButton, Qt.ControlModifier)
    assert w.model.flagged[2][3]
    assert not w.model.placed  # it flagged; it didn't dig


def test_counter_shows_mines_left(qtbot):
    w = make(qtbot)
    counter = w.findChild(QLabel, "mine-counter")
    assert "99 left" in counter.text()
    click(qtbot, w, 3, 2, Qt.RightButton)
    assert "98 left" in counter.text()


def test_tiles_are_square_and_grow(qtbot):
    w = make(qtbot, size=(900, 680))
    small = w.board.tile_px()
    r = w.board.cell_rect(0, 0)
    assert small >= 20 and r.width() == r.height()
    w.resize(1600, 1100)
    qtbot.wait(50)
    assert w.board.tile_px() > small


def test_all_tiles_visible_at_minimum_size(qtbot):
    w = make(qtbot, size=(900, 680))
    assert w.board.rect().contains(w.board.cell_rect(17, 13))


def test_clicks_hit_the_right_square_at_two_sizes(qtbot):
    w = make(qtbot, size=(900, 680))
    for size in ((900, 680), (1600, 1100)):
        w.resize(*size)
        qtbot.wait(50)
        assert w.board.cell_at(w.board.cell_rect(5, 4).center()) == (5, 4)
        assert w.board.cell_at(w.board.cell_rect(17, 13).center()) == (17, 13)


def test_hard_board_fits_minimum_window(qtbot):
    w = make(qtbot, size=(900, 600))
    b = w.board
    assert b.tile_px() >= 20
    assert b.rect().contains(b.cell_rect(23, 19))
