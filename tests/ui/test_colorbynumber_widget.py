from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QPushButton

import random

from notcrypto.games.colorbynumber import PICTURES, TARGET, UNPAINTED
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.colorbynumber import ColorByNumberWidget


def make(qtbot, size=(1100, 800), **kw):
    kw.setdefault("picture", TARGET)
    w = ColorByNumberWidget(progress_label="Game 1/6", **kw)
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_registered():
    assert GAME_WIDGETS["colorbynumber"] is ColorByNumberWidget


def test_done_with_blank_grid_loses(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "done"), Qt.LeftButton)
    assert sig.args == [False]


def test_done_when_complete_wins(qtbot):
    w = make(qtbot)
    for y, row in enumerate(TARGET):
        for x, c in enumerate(row):
            w.model.paint(x, y, c)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "done"), Qt.LeftButton)
    assert sig.args == [True]


def test_click_paints_selected_color(qtbot):
    w = make(qtbot)
    w.select(3)
    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=w.grid.cell_rect(2, 1).center())
    assert w.model.cells[1][2] == 3


def test_swatch_click_selects(qtbot):
    w = make(qtbot)
    qtbot.mouseClick(w.findChild(QAbstractButton, "swatch-5"), Qt.LeftButton)
    assert w.selected == 5


def test_drag_paints_a_line(qtbot):
    w = make(qtbot)
    w.select(2)
    g = w.grid
    qtbot.mousePress(g, Qt.LeftButton, pos=g.cell_rect(0, 0).center())
    qtbot.mouseMove(g, g.cell_rect(5, 0).center())
    qtbot.mouseRelease(g, Qt.LeftButton, pos=g.cell_rect(5, 0).center())
    assert [w.model.cells[0][x] for x in range(6)] == [2] * 6
    assert w.model.cells[0][6] == UNPAINTED


def test_number_keys_select(qtbot):
    w = make(qtbot)
    qtbot.keyClick(w, "7")
    assert w.selected == 7


def test_whole_grid_visible_at_minimum_size(qtbot):
    w = make(qtbot, size=(900, 680))
    assert w.grid.rect().contains(w.grid.cell_rect(39, 19))
    assert w.grid.cell_rect(0, 0).width() >= 14


def test_clicks_hit_the_right_cell_at_two_sizes(qtbot):
    w = make(qtbot, size=(900, 680))
    for size in ((900, 680), (1600, 1100)):
        w.resize(*size)
        qtbot.wait(50)
        assert w.grid.cell_at(w.grid.cell_rect(7, 3).center()) == (7, 3)
        assert w.grid.cell_at(w.grid.cell_rect(39, 19).center()) == (39, 19)


def test_eraser_unpaints_a_cell(qtbot):
    w = make(qtbot)
    pos = w.grid.cell_rect(3, 2).center()
    w.select(4)
    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=pos)
    assert w.model.cells[2][3] == 4
    eraser = w.findChild(QPushButton, "swatch-eraser")
    assert eraser.focusPolicy() == Qt.NoFocus
    qtbot.mouseClick(eraser, Qt.LeftButton)
    assert w.selected == UNPAINTED
    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=pos)
    assert w.model.cells[2][3] == UNPAINTED


def test_e_key_picks_the_eraser_and_digits_switch_back(qtbot):
    w = make(qtbot)
    qtbot.keyClick(w, Qt.Key_E)
    assert w.selected == UNPAINTED
    qtbot.keyClick(w, Qt.Key_7)
    assert w.selected == 7


def _paint_by_hand(qtbot, w, target):
    """Paint like a player: number key for the color, then a real click on each cell."""
    for color in range(10):
        qtbot.keyClick(w, str(color))
        for y, row in enumerate(target):
            for x, c in enumerate(row):
                if c == color:
                    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=w.grid.cell_rect(x, y).center())


def _press_done(qtbot, w):
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "done"), Qt.LeftButton)
    return sig.args[0]


def test_target_is_a_full_40_by_20_grid_of_palette_numbers():
    from notcrypto.games.colorbynumber import GRID_H, GRID_W, PALETTE
    assert len(TARGET) == GRID_H and all(len(row) == GRID_W for row in TARGET)
    assert {c for row in TARGET for c in row} <= set(range(len(PALETTE)))


def test_painting_by_hand_every_cell_wins_at_two_sizes(qtbot):
    for size in ((1100, 800), (900, 680)):
        w = make(qtbot, size)
        _paint_by_hand(qtbot, w, TARGET)
        assert w.model.cells == TARGET
        assert _press_done(qtbot, w) is True


def test_one_wrong_shade_loses(qtbot):
    w = make(qtbot)
    _paint_by_hand(qtbot, w, TARGET)
    y, x = 6, 10  # a "7" cell
    assert TARGET[y][x] == 7
    qtbot.keyClick(w, "0")
    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=w.grid.cell_rect(x, y).center())
    assert w.model.wrong_count() == 1
    assert _press_done(qtbot, w) is False


def test_one_erased_cell_loses(qtbot):
    w = make(qtbot)
    _paint_by_hand(qtbot, w, TARGET)
    qtbot.keyClick(w, Qt.Key_E)
    qtbot.mouseClick(w.grid, Qt.LeftButton, pos=w.grid.cell_rect(0, 0).center())
    assert w.model.wrong_count() == 1
    assert _press_done(qtbot, w) is False


def test_each_run_picks_one_of_the_five_pictures(qtbot):
    seen = set()
    for seed in range(40):
        w = ColorByNumberWidget(rng=random.Random(seed))
        qtbot.addWidget(w)
        name = next(n for n, g in PICTURES.items() if g == w.model.target)
        seen.add(name)
    assert seen == set(PICTURES)


def test_a_given_picture_is_used(qtbot):
    w = make(qtbot, picture=PICTURES["ghost"])
    assert w.model.target == PICTURES["ghost"]


def test_every_picture_can_be_painted_by_hand_and_won(qtbot):
    for name, grid in PICTURES.items():
        w = make(qtbot, size=(900, 680), picture=grid)
        _paint_by_hand(qtbot, w, grid)
        assert _press_done(qtbot, w) is True, name
