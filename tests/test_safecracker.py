import random

from notcrypto.games.safecracker import DIAL, DIRECTIONS, SafeModel

R, L = +1, -1


def spin(m, delta, n):
    return [m.turn(delta) for _ in range(n)]


def test_directions_are_right_left_right():
    assert DIAL == 100
    assert DIRECTIONS == (R, L, R)


def test_landing_on_the_number_clicks():
    m = SafeModel(combo=(5, 90, 10))
    assert spin(m, R, 5) == ["move"] * 4 + ["click"]
    assert m.position == 5


def test_one_notch_past_slips_back_to_the_start_with_the_same_combo():
    m = SafeModel(combo=(5, 90, 10))
    spin(m, R, 5)
    assert m.turn(R) == "slip"
    assert (m.position, m.step, m.combo) == (0, 0, (5, 90, 10))


def test_reversing_on_the_number_locks_it_in():
    m = SafeModel(combo=(5, 90, 10))
    spin(m, R, 5)
    assert m.turn(L) == "locked"
    assert (m.step, m.position) == (1, 4)


def test_reversing_on_a_wrong_number_slips():
    m = SafeModel(combo=(5, 90, 10))
    spin(m, R, 3)
    assert m.turn(L) == "slip"
    assert (m.position, m.step, m.combo) == (0, 0, (5, 90, 10))


def test_full_solve_one_notch_at_a_time_opens():
    m = SafeModel(combo=(5, 90, 10))
    spin(m, R, 5)              # 0 -> 5, click
    m.turn(L)                  # lock 5, now at 4
    spin(m, L, 14)             # 4 -> 0 -> 90 (wraps), click on the last
    assert m.position == 90 and m.step == 1
    assert m.turn(R) == "locked"       # lock 90, now at 91
    res = spin(m, R, 19)       # 91 -> 99 -> 0 -> 10
    assert res[-1] == "click" and m.position == 10
    assert m.turn(L) == "open"
    assert m.step == 3
    assert m.turn(R) == "open"  # nothing moves once it's open
    assert m.position == 10


def test_wraps_around_both_ways():
    m = SafeModel(combo=(99, 1, 50))
    res = spin(m, R, 99)
    assert res[-1] == "click" and m.position == 99
    assert m.turn(L) == "locked" and m.position == 98   # locked 99, step 2 turns left
    spin(m, L, 97)             # 98 -> 1
    assert m.position == 1
    assert m.turn(R) == "locked"
    # going left past 0 to 99 clicks nothing for step 2
    m2 = SafeModel(combo=(1, 99, 0))
    spin(m2, R, 1)
    m2.turn(L)                 # at 0
    assert m2.turn(L) == "click" and m2.position == 99


def test_lock_right_onto_the_next_number_clicks():
    m = SafeModel(combo=(5, 4, 10))
    spin(m, R, 5)
    assert m.turn(L) == "click"   # locking moves to 4, which is the next number
    assert m.step == 1


def test_random_combos_never_start_on_zero_and_differ():
    combos = {SafeModel(rng=random.Random(s)).combo for s in range(50)}
    assert len(combos) > 40
    assert all(c[0] != 0 and all(0 <= n < 100 for n in c) for c in combos)


def test_notches_to_go_counts_in_the_turning_direction():
    m = SafeModel(combo=(5, 90, 10))
    assert m.notches_to_go() == 5            # 0 → 5 turning right
    spin(m, R, 5)
    assert m.notches_to_go() == 0
    m.turn(L)                                # lock 5, now at 4 turning left toward 90
    assert m.notches_to_go() == 14           # 4, 3, … 0, 99, … 90
    spin(m, L, 13)
    assert m.notches_to_go() == 1
