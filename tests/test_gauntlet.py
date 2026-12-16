import random

from notcrypto.gauntlet import GAME_IDS, Gauntlet, new_gauntlet


def test_always_five_unique_games():
    for seed in range(20):
        g = new_gauntlet(random.Random(seed))
        assert sorted(g.order) == sorted(GAME_IDS)
        assert len(g.order) == 5


def test_win_advances():
    g = Gauntlet(list(GAME_IDS))
    g.win()
    assert g.index == 1 and g.current == GAME_IDS[1]
    assert g.progress == (2, 5)


def test_fail_goes_back_one():
    g = Gauntlet(list(GAME_IDS))
    for _ in range(3):
        g.win()
    g.fail()
    assert g.index == 2


def test_fail_on_first_stays_first():
    g = Gauntlet(list(GAME_IDS))
    g.fail()
    assert g.index == 0


def test_done_after_five_wins():
    g = Gauntlet(list(GAME_IDS))
    for _ in range(4):
        g.win()
        assert not g.done
    g.win()
    assert g.done
