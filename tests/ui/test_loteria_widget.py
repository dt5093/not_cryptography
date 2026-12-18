import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton

from notcrypto.games.loteria import CARDS
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.loteria import CALL_SECONDS, FIRST_CALL_SECONDS, LoteriaWidget


def make(qtbot, size=(1100, 800)):
    w = LoteriaWidget(progress_label="Game 6/6", rng=random.Random(3))
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    w._timer.stop()  # tests drive the caller with advance()
    return w


def first_call(w):
    w.advance(FIRST_CALL_SECONDS + 0.01)


def next_call(w):
    w.advance(CALL_SECONDS + 0.01)


def click_cell(qtbot, w, row, col):
    qtbot.mouseClick(w.tabla, Qt.LeftButton, pos=w.tabla.cell_rect(row, col).center())


def mark_if_mine(qtbot, w):
    cell = w.game.you.where(w.game.current)
    if cell:
        click_cell(qtbot, w, *cell)
    return cell


def call_until_mine(qtbot, w):
    first_call(w)
    while w.game.you.where(w.game.current) is None:
        next_call(w)
    return w.game.you.where(w.game.current)


def caller_name(w):
    return CARDS[w.caller_card.card_index].name


def test_registered_without_a_countdown():
    assert GAME_WIDGETS["loteria"] is LoteriaWidget
    assert LoteriaWidget.TIME_LIMIT is None
    assert CALL_SECONDS == 3.0


def test_the_caller_calls_a_card(qtbot):
    w = make(qtbot)
    assert w.game.current is None
    first_call(w)
    card = CARDS[w.game.current]
    assert caller_name(w) == card.name
    assert w.findChild(QLabel, "loteria-riddle").text() == card.riddle


def test_clicking_the_called_card_drops_a_bean(qtbot):
    w = make(qtbot)
    cell = call_until_mine(qtbot, w)
    click_cell(qtbot, w, *cell)
    assert cell in w.game.you.marked


def test_clicking_an_uncalled_card_does_nothing(qtbot):
    w = make(qtbot)
    first_call(w)
    cell = next((r, c) for r in range(5) for c in range(4)
                if w.game.you.cards[r][c] not in w.game.called)
    click_cell(qtbot, w, *cell)
    assert cell not in w.game.you.marked
    assert not w.is_finished


def test_missing_a_call_loses_when_the_next_card_comes(qtbot):
    w = make(qtbot)
    call_until_mine(qtbot, w)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        next_call(w)
    assert sig.args == [False]


def test_shouting_with_a_line_wins(qtbot):
    w = make(qtbot)
    first_call(w)
    w.game.you.marked |= {(0, c) for c in range(4)}
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "loteria-shout"), Qt.LeftButton)
    assert sig.args == [True]


def test_shouting_without_a_line_loses(qtbot):
    w = make(qtbot)
    first_call(w)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "loteria-shout"), Qt.LeftButton)
    assert sig.args == [False]


def test_a_neighbor_who_wins_starts_a_fresh_round_not_a_loss(qtbot):
    w = make(qtbot)
    first_call(w)
    mark_if_mine(qtbot, w)
    abuela = w.game.opponents[2]
    abuela.boards[0].marked |= {(2, c) for c in range(4)}
    w.advance(abuela.shout_delay + 0.01)
    assert not w.is_finished
    assert w.game.round == 2
    assert w.game.current is None
    assert "Abuela" in w.findChild(QLabel, "loteria-message").text()


def test_you_beat_a_slow_neighbor_by_shouting_first(qtbot):
    w = make(qtbot)
    first_call(w)
    mark_if_mine(qtbot, w)
    w.game.opponents[0].boards[0].marked |= {(1, c) for c in range(4)}   # Mateo, slow
    w.game.you.marked |= {(3, c) for c in range(4)}
    w.advance(1.0)                                                         # Mateo waits 2.6 s
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.mouseClick(w.findChild(QPushButton, "loteria-shout"), Qt.LeftButton)
    assert sig.args == [True]


def test_the_caller_stops_while_paused(qtbot):
    w = make(qtbot)
    w.paused = True
    w.advance(30)
    assert w.game.current is None and not w.is_finished


def test_keeping_up_for_a_whole_round_never_loses(qtbot):
    w = make(qtbot)
    first_call(w)
    for _ in range(60):
        mark_if_mine(qtbot, w)
        if w.game.you_have_line() or w.game.round > 1:
            break
        next_call(w)
    assert not w.is_finished


def test_neighbors_show_their_boards_and_names(qtbot):
    w = make(qtbot)
    names = [p.opponent.name for p in w.neighbor_panels]
    assert names == ["Mateo", "Don Chuy", "Abuela"]


def test_fits_the_smallest_window(qtbot):
    w = make(qtbot, size=(900, 600))
    t = w.tabla
    assert t.cell_rect(4, 3).bottom() <= t.height() and t.cell_rect(4, 3).right() <= t.width()
    assert t.cell_rect(0, 0).height() >= 60
    for p in w.neighbor_panels:
        assert p.isVisible() and p.height() >= 90
    shout = w.findChild(QPushButton, "loteria-shout")
    assert w.rect().contains(shout.mapTo(w, shout.rect().bottomRight()))


def test_the_caller_shows_the_called_card_as_a_card(qtbot):
    w = make(qtbot)
    assert w.caller_card.card_index is None
    first_call(w)
    assert w.caller_card.card_index == w.game.current
    shape = w.caller_card.card_rect()
    assert w.caller_card.rect().contains(shape) and shape.height() > shape.width()   # a playing-card shape


def test_card_labels_are_capitals_that_fit(qtbot):
    """Every name fits across the smallest card, even in a much wider fallback font."""
    from PySide6.QtGui import QFontMetrics
    from notcrypto.ui.games.loteria import name_font_for
    for spacing in (0.0, 2.0):
        for card in CARDS:
            font, text, squeeze = name_font_for(card, 70, 14, spacing)
            assert text == card.name.upper()
            assert 0.6 <= squeeze <= 1.0, card.name
            width = QFontMetrics(font).horizontalAdvance(text) * squeeze
            assert width <= 70 + 0.5, card.name


# Alex calls the cards --------------------------------------------------------------

def record_calls(monkeypatch):
    from notcrypto import audio
    said = []
    monkeypatch.setattr(audio, "call_card", said.append)
    return said


def test_alex_calls_each_card_as_it_is_drawn(qtbot, monkeypatch):
    said = record_calls(monkeypatch)
    w = make(qtbot)
    assert said == []
    first_call(w)
    assert said == [CARDS[w.game.current].number]
    mark_if_mine(qtbot, w)
    next_call(w)
    assert len(said) == 2 and said[-1] == CARDS[w.game.current].number


def test_alex_shouts_when_a_neighbor_wins(qtbot, monkeypatch):
    from notcrypto import audio
    said = record_calls(monkeypatch)
    w = make(qtbot)
    first_call(w)
    mark_if_mine(qtbot, w)
    abuela = w.game.opponents[2]
    abuela.boards[0].marked |= {(2, c) for c in range(4)}
    w.advance(abuela.shout_delay + 0.01)
    assert said[-1] == audio.SHOUT


def test_a_missed_card_is_not_followed_by_another_call(qtbot, monkeypatch):
    said = record_calls(monkeypatch)
    w = make(qtbot)
    call_until_mine(qtbot, w)
    before = len(said)
    next_call(w)
    assert w.is_finished and len(said) == before


def test_beans_leave_the_picture_visible(qtbot):
    """A bean sits in the card's top right corner, not in the middle of the art."""
    from notcrypto.ui.games.loteria import bean_rect
    w = make(qtbot)
    card = w.tabla.cell_rect(0, 0)
    bean = bean_rect(card)
    assert card.contains(bean.toRect())
    assert not bean.contains(card.center())
    assert bean.width() * bean.height() < card.width() * card.height() * 0.1
