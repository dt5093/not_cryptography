from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton

from notcrypto.games.colorbynumber import TARGET, UNPAINTED
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.colorbynumber import ColorByNumberWidget


def make(qtbot, size=(1100, 800)):
    w = ColorByNumberWidget(progress_label="Game 1/5")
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
    qtbot.mouseClick(w.findChild(QPushButton, "swatch-5"), Qt.LeftButton)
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
