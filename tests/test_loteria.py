import random

from notcrypto.games.loteria import CARDS, COLS, ROWS, Board, lines


# The deck --------------------------------------------------------------------

def test_deck_is_54_unique_cards_with_a_picture_and_riddle():
    assert len(CARDS) == 54
    assert len({c.name for c in CARDS}) == 54
    assert len({c.picture for c in CARDS}) == 54
    for c in CARDS:
        assert c.name and c.picture and c.riddle, c
        assert len(c.riddle) <= 60, c.name


def test_deck_leaves_out_the_two_stereotype_cards():
    names = {c.name for c in CARDS}
    assert "El Negrito" not in names and "El Apache" not in names
    assert {"El Gallo", "La Sirena", "La Luna", "El Alacrán", "La Rana"} <= names


def test_cards_carry_the_traditional_numbers_in_order():
    assert [c.number for c in CARDS] == list(range(1, 55))
    by_name = {c.name: c.number for c in CARDS}
    assert by_name["El Gallo"] == 1 and by_name["El Diablito"] == 2
    assert by_name["El Camarón"] == 30 and by_name["La Calavera"] == 42
    assert by_name["La Rana"] == 54
    # the two swapped cards take the numbers of the ones they replace
    assert by_name["El Elote"] == 26 and by_name["La Piñata"] == 38


def test_every_card_has_its_own_bold_background():
    import re
    for c in CARDS:
        assert re.fullmatch(r"#[0-9a-f]{6}", c.color), c
    assert len({c.color for c in CARDS}) >= 6
    by_name = {c.name: c.color for c in CARDS}
    assert by_name["El Camarón"] == by_name["La Sandía"]      # both yellow, like the classic deck
    assert by_name["La Luna"] != by_name["La Calavera"]


# The board ---------------------------------------------------------------------

def test_board_is_5_high_4_across_of_different_cards():
    b = Board.deal(random.Random(1))
    assert (ROWS, COLS) == (5, 4)
    assert len(b.cards) == 5 and all(len(r) == 4 for r in b.cards)
    flat = [c for r in b.cards for c in r]
    assert len(set(flat)) == 20


def test_lines_are_rows_columns_and_corners():
    ls = lines()
    assert len(ls) == 5 + 4 + 1
    assert {(0, 0), (0, 1), (0, 2), (0, 3)} in ls            # a row of 4
    assert {(r, 2) for r in range(5)} in ls                    # a column of 5
    assert {(0, 0), (0, 3), (4, 0), (4, 3)} in ls              # four corners


def test_no_diagonals():
    assert all(len(line) in (4, 5) for line in lines())
    assert {(i, i) for i in range(4)} not in lines()


def test_has_line_needs_a_whole_line():
    b = Board.deal(random.Random(2))
    for c in range(3):
        b.marked.add((1, c))
    assert not b.has_line()
    b.marked.add((1, 3))
    assert b.has_line()


def test_corners_count():
    b = Board.deal(random.Random(3))
    b.marked |= {(0, 0), (0, 3), (4, 0)}
    assert not b.has_line()
    b.marked.add((4, 3))
    assert b.has_line()


def test_where_finds_a_card():
    b = Board.deal(random.Random(4))
    card = b.cards[3][2]
    assert b.where(card) == (3, 2)
    other = next(i for i in range(54) if all(i not in r for r in b.cards))
    assert b.where(other) is None


# The neighbors -------------------------------------------------------------------

from notcrypto.games.loteria import LoteriaGame, Opponent  # noqa: E402


def game(seed=0):
    return LoteriaGame(rng=random.Random(seed))


def test_three_neighbors_with_unequal_boards():
    g = game()
    mateo, chuy, abuela = g.opponents
    assert [o.name for o in g.opponents] == ["Mateo", "Don Chuy", "Abuela"]
    assert [len(o.boards) for o in g.opponents] == [1, 2, 3]
    assert abuela.shout_delay < 1.5 < chuy.shout_delay < mateo.shout_delay < 3.0


def hear_many(o, n=2000, seed=0):
    """Fraction of on-board calls the neighbor actually marks."""
    rng = random.Random(seed)
    hits = total = 0
    for i in range(n):
        board = o.boards[0]
        board.marked.clear()
        card = board.cards[i % 5][i % 4]
        o.hear(card, rng)
        total += 1
        hits += board.where(card) in board.marked
    return hits / total


def test_abuela_never_misses():
    assert hear_many(game().opponents[2]) == 1.0


def test_mateo_misses_about_four_in_ten():
    assert 0.5 < hear_many(game().opponents[0]) < 0.7


def test_don_chuy_misses_only_while_chatting():
    chuy = game().opponents[1]
    rng = random.Random(0)
    saw_chat = False
    for i in range(2000):
        board = chuy.boards[0]
        board.marked.clear()
        card = board.cards[i % 5][i % 4]
        chatting_before = chuy.chatting > 0
        chuy.hear(card, rng)
        marked = board.where(card) in board.marked
        if chatting_before:
            saw_chat = True
            assert not marked
            assert chuy.line            # a speech bubble while he gossips
        elif chuy.chatting == 0:
            assert marked
    assert saw_chat


def test_neighbors_mark_every_board_they_play():
    abuela = game().opponents[2]
    card = abuela.boards[1].cards[0][0]
    abuela.hear(card, random.Random(0))
    for b in abuela.boards:
        where = b.where(card)
        assert where is None or where in b.marked


# A round -----------------------------------------------------------------------

def test_first_call_draws_a_card():
    g = game()
    assert g.call() == "called"
    assert g.current is not None and g.called == [g.current]


def test_you_can_only_mark_called_cards():
    g = game()
    g.call()
    uncalled = next(cell for cell in ((r, c) for r in range(5) for c in range(4))
                    if g.you.cards[cell[0]][cell[1]] not in g.called)
    assert g.mark(*uncalled) is False
    assert uncalled not in g.you.marked


def call_until_on_my_board(g):
    while True:
        assert g.call() == "called"
        if g.you.where(g.current) is not None:
            return g.you.where(g.current)


def test_marking_the_called_card_sticks():
    g = game()
    cell = call_until_on_my_board(g)
    assert g.mark(*cell) is True
    assert cell in g.you.marked


def test_missing_a_call_loses_at_the_next_call():
    g = game()
    call_until_on_my_board(g)
    assert g.call() == "missed"


def test_a_card_not_on_your_board_needs_nothing():
    g = game()
    while True:
        assert g.call() == "called"
        if g.you.where(g.current) is None:
            break
    assert g.call() == "called"   # nothing to mark, so nothing was missed


def test_you_have_a_line_only_with_a_whole_line():
    g = game()
    assert not g.you_have_line()
    g.you.marked |= {(2, c) for c in range(4)}
    assert g.you_have_line()


def test_neighbors_hear_each_call_and_report_lines():
    g = game()
    for _ in range(54):
        if g.call() != "called":
            break
        cell = g.you.where(g.current)
        if cell:
            g.mark(*cell)
        if g.opponent_winners():
            break
    assert g.opponent_winners()   # with six neighbor boards, someone gets a line


def test_new_round_deals_fresh_boards_and_shuffles():
    g = game()
    old = [row[:] for row in g.you.cards]
    g.call()
    g.new_round()
    assert g.called == [] and g.current is None and g.you.marked == set()
    assert g.you.cards != old
    assert [len(o.boards) for o in g.opponents] == [1, 2, 3]
    assert all(not b.marked for o in g.opponents for b in o.boards)


def test_rounds_counter():
    g = game()
    assert g.round == 1
    g.new_round()
    assert g.round == 2


def test_odds_a_sharp_player_wins_about_one_round_in_five():
    """A player who never misses and shouts 1.5 s after the call: Abuela wins most rounds,
    Mateo almost none, and you about one in five (so a game is ~5 minutes)."""
    from collections import Counter
    g = game(7)
    wins = Counter()
    for _ in range(1500):
        while True:
            assert g.call() == "called"
            cell = g.you.where(g.current)
            if cell:
                g.mark(*cell)
            shouts = [(o.shout_delay, o.name) for o in g.opponents if o.has_line()]
            if g.you_have_line():
                shouts.append((1.5, "You"))
            if shouts:
                wins[min(shouts)[1]] += 1
                break
        g.new_round()
    share = {k: v / 1500 for k, v in wins.items()}
    assert 0.12 < share["You"] < 0.30, share
    assert share["Abuela"] > share["Don Chuy"] > share.get("Mateo", 0), share
