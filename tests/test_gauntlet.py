import random

from notcrypto.gauntlet import GAME_IDS, Gauntlet, new_gauntlet


def test_always_six_unique_games():
    for seed in range(20):
        g = new_gauntlet(random.Random(seed))
        assert sorted(g.order) == sorted(GAME_IDS)
        assert len(g.order) == 6
        assert "loteria" in g.order


def test_win_advances():
    g = Gauntlet(list(GAME_IDS))
    g.win()
    assert g.index == 1 and g.current == GAME_IDS[1]
    assert g.progress == (2, 6)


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


def test_done_after_six_wins():
    g = Gauntlet(list(GAME_IDS))
    for _ in range(5):
        g.win()
        assert not g.done
    g.win()
    assert g.done


def test_no_text_still_says_five_games():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    files = [*root.joinpath("notcrypto").rglob("*.py"), root / "README.md", root / "FRIENDS.md"]
    for f in files:
        text = f.read_text(encoding="utf-8").lower()
        for phrase in ("five games", "five-game", "all five", "the five", "five mini", "five infuriating"):
            assert phrase not in text, (f.name, phrase)
