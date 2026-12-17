import random

from notcrypto.games.runaway import FLEE_RADIUS, RunawayModel


def model(seed=0):
    return RunawayModel(80, 24, rng=random.Random(seed))


def test_flee_moves_out_of_radius():
    m = model()
    for _ in range(200):
        mx, my = m.x + 2, m.y + 1  # mouse on the button
        assert m.near(mx, my)
        m.flee(mx, my)
        assert not m.near(mx, my)


def test_stays_in_arena():
    m = model(1)
    for _ in range(1000):
        m.flee(m.x, m.y)
        assert 0 <= m.x <= 80 - m.btn_w
        assert 0 <= m.y <= 24 - m.btn_h


def test_no_slowdown():
    m = model(2)
    for _ in range(100):
        old = (m.x, m.y)
        m.flee(m.x, m.y)
        assert (m.x, m.y) != old


def test_near_and_hit():
    m = model(3)
    m.x, m.y = 10, 5
    assert m.hit(10, 5) and m.hit(21, 7)
    assert not m.hit(22, 7)
    assert m.near(10 - FLEE_RADIUS, 5)
    assert not m.near(10 - FLEE_RADIUS - 1, 5)




def test_dizzy_right_after_a_teleport():
    from notcrypto.games.runaway import DIZZY_SECONDS
    assert DIZZY_SECONDS == 0.8
    m = model(4)
    assert not m.dizzy(100.0)
    m.flee(m.x, m.y, now=100.0)
    assert m.dizzy(100.0) and m.dizzy(100.79)
    assert not m.dizzy(100.81)
