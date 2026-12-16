import pytest

from conftest import GameHarness
from notcrypto.games.pleasewait import NeedleModel, PleaseWaitScreen


def test_waiting_full_hour_finishes():
    m = NeedleModel()
    for _ in range(3600):
        assert not m.finished
        m.tick(1.0)
    assert m.finished


def test_slow_drag_finishes():
    m = NeedleModel()
    m.grab()
    frac = 0.0
    for _ in range(20):
        frac += 0.05
        m.tick(1.0)
        m.drag_to(frac, 1.0)
        assert m.held
    assert m.finished


def test_fast_drag_slips():
    m = NeedleModel()
    m.grab()
    m.drag_to(0.3, 1.0)  # 0.3/s, way over the limit
    assert not m.held
    assert m.pos == pytest.approx(0.0)


def test_slip_drops_needle_back():
    m = NeedleModel()
    m.grab()
    for i in range(1, 11):
        m.drag_to(0.05 * i, 1.0)
    assert m.pos == pytest.approx(0.5)
    m.drag_to(0.9, 0.1)  # yank
    assert not m.held
    assert m.pos == pytest.approx(0.4)


def test_release_slips_back_to_floor():
    m = NeedleModel()
    m.grab()
    for i in range(1, 11):
        m.drag_to(0.05 * i, 1.0)
    m.release()
    m.tick(10.0)
    assert m.pos == pytest.approx(10 / 3600)


def test_never_below_time_floor():
    m = NeedleModel()
    m.tick(1800)
    m.grab()
    m.drag_to(0.0, 1.0)
    assert m.pos == pytest.approx(0.5)
    m.release()
    m.tick(1.0)
    assert m.pos >= 1801 / 3600 - 1e-9


def test_drag_ignored_unless_held():
    m = NeedleModel()
    m.drag_to(0.01, 1.0)
    assert m.pos == 0.0


async def test_screen_wins_when_needle_reaches_finish():
    app = GameHarness(lambda: PleaseWaitScreen())
    async with app.run_test(size=(100, 45)) as pilot:
        app.screen.model.pos = 1.0
        await pilot.pause(0.3)
    assert app.result is True


async def test_grab_and_yank_slips():
    app = GameHarness(lambda: PleaseWaitScreen())
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.mouse_down("#track", offset=(0, 1))
        assert app.screen.model.held
        await pilot.hover("#track", offset=(60, 1))
        assert not app.screen.model.held
        assert app.result is None
