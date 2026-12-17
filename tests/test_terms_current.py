import re

from notcrypto.terms import PACK_NAMES, TERMS_TEXT, _CLAUSES

TEXT = TERMS_TEXT.lower()


def test_no_leftovers_from_old_versions():
    for stale in ("decrypt button", "runaway", "legs", "50 mines", "50_mines", "the hint will not help",
                  "the mascot is, however, available", "time limits are enforced"):
        assert stale not in TEXT and all(stale not in p for p in PACK_NAMES), stale


def test_mentions_every_current_game():
    for word in ("safe", "dial", "pink", "piano", "mercy sheet", "please wait", "minesweeper",
                 "99", "lotería", "abuela", "mateo", "don chuy", "six games", "five pictures"):
        assert word in TEXT, word
    assert any("loteria" in p or "abuela" in p for p in PACK_NAMES)
    assert any("99_mines" in p for p in PACK_NAMES)


def test_the_clause_that_cites_another_clause_points_at_the_disputes_clause():
    for i, clause in enumerate(_CLAUSES, 1):
        m = re.search(r"clause (\d+)", clause)
        if m:
            target = _CLAUSES[int(m.group(1)) - 1]
            assert "disputes" in target.lower(), (i, target)
