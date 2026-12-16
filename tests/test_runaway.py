import asyncio
import random

from conftest import GameHarness
from notcrypto.games.runaway import FLEE_RADIUS, RunawayModel, RunawayScreen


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


class QuickRunaway(RunawayScreen):
    TIME_LIMIT = 0.3


async def test_timeout_fails():
    app = GameHarness(lambda: QuickRunaway(rng=random.Random(0)))
    async with app.run_test(size=(100, 45)) as pilot:
        await asyncio.sleep(0.6)
        await pilot.pause()
    assert app.result is False


async def test_click_button_wins():
    app = GameHarness(lambda: RunawayScreen(rng=random.Random(0)))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.pause()
        await pilot.click("#run-button", offset=(1, 1))
        await pilot.pause()
    assert app.result is True


async def test_hover_makes_it_flee():
    app = GameHarness(lambda: RunawayScreen(rng=random.Random(0)))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.pause()
        screen = app.screen
        before = (screen.model.x, screen.model.y)
        await pilot.hover("#run-button", offset=(1, 1))
        await pilot.pause()
        assert (screen.model.x, screen.model.y) != before
        assert app.result is None


async def test_button_not_keyboard_focusable():
    app = GameHarness(lambda: RunawayScreen(rng=random.Random(0)))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.press("tab", "enter", "space")
        await pilot.pause()
    assert app.result is None
