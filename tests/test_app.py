import random
from pathlib import Path

from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static

from notcrypto import games
from notcrypto.app import (
    DownloadScreen,
    GauntletScreen,
    HomeScreen,
    LockScreen,
    NotCryptoApp,
    TermsScreen,
    TooSmallScreen,
    UnlockScreen,
    clean_path,
)
from notcrypto.fileformat import lock_file
from notcrypto.games.base import GameScreen
from notcrypto.gauntlet import GAME_IDS

SIZE = (100, 45)


def make_app(**kw):
    return NotCryptoApp(rng=random.Random(0), fast=True, **kw)


async def wait_for(pilot, cond, timeout=3.0):
    for _ in range(int(timeout / 0.05)):
        if cond():
            return
        await pilot.pause(0.05)
    screen = pilot.app.screen
    messages = [str(w.content) for w in screen.query("#message, #mk-message")]
    raise AssertionError(f"condition never met; screen is {screen}; message: {messages}")


async def click_when_ready(pilot, selector):
    """Click a widget only once it has been laid out (slow CI machines lag behind)."""
    app = pilot.app
    await wait_for(pilot, lambda: bool(app.screen.query(selector))
                   and app.screen.query_one(selector).region.area > 0)
    await pilot.pause(0.05)
    await pilot.click(selector)


async def get_to_home(pilot):
    app = pilot.app
    await wait_for(pilot, lambda: isinstance(app.screen, TermsScreen))
    app.screen.query_one("#terms-scroll").scroll_end(animate=False)
    await wait_for(pilot, lambda: not app.screen.query_one("#agree").disabled)
    await click_when_ready(pilot, "#agree")
    await wait_for(pilot, lambda: any(isinstance(s, HomeScreen) for s in app.screen_stack))
    await pilot.pause(0.1)


async def test_launch_shows_terms_first():
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, TermsScreen)


async def test_agree_disabled_until_scrolled():
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        agree = app.screen.query_one("#agree", Button)
        assert agree.disabled
        app.screen.query_one("#terms-scroll").scroll_end(animate=False)
        await pilot.pause(0.1)
        assert not agree.disabled


async def test_disagree_three_times_proceeds():
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        for _ in range(3):
            assert isinstance(app.screen, TermsScreen)
            await click_when_ready(pilot, "#disagree")
            await pilot.pause(0.3)  # Textual buttons ignore presses during their press animation
        await click_when_ready(pilot, "#disagree")
        await wait_for(pilot, lambda: isinstance(app.screen, (DownloadScreen, HomeScreen)))


async def test_download_then_home():
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)


async def test_lock_flow_writes_annoyed(tmp_path):
    src = tmp_path / "secret plans.txt"
    src.write_bytes(b"world domination")
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await click_when_ready(pilot, "#lock")
        await wait_for(pilot, lambda: isinstance(app.screen, LockScreen))
        app.screen.query_one("#path", Input).value = f"'{src}' "
        await click_when_ready(pilot, "#do-lock")
        await wait_for(pilot, lambda: (tmp_path / "secret plans.txt.annoyed").exists(), timeout=8)
    assert (tmp_path / "secret plans.txt.annoyed").exists()
    assert not src.exists()  # locking replaces the original


async def test_unlock_bad_file_shows_error(tmp_path):
    bad = tmp_path / "nope.annoyed"
    bad.write_bytes(b"lol")
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await click_when_ready(pilot, "#unlock")
        await wait_for(pilot, lambda: isinstance(app.screen, UnlockScreen))
        app.screen.query_one("#path", Input).value = str(bad)
        await click_when_ready(pilot, "#do-unlock")
        msg = app.screen.query_one("#message", Static)
        await wait_for(pilot, lambda: "isn't an .annoyed" in str(msg.content), timeout=8)
        assert isinstance(app.screen, UnlockScreen)


def stub_games(monkeypatch, script):
    """Replace every game with a stub that dismisses with the next scripted result."""
    results = iter(script)

    class Stub(GameScreen):
        TITLE = "stub"

        def on_mount(self):
            super().on_mount()
            result = next(results)
            if result is not None:
                self.set_timer(0.01, lambda: self._finish(result))

    for gid in GAME_IDS:
        monkeypatch.setitem(games.GAME_SCREENS, gid, Stub)


async def test_gauntlet_win_all_writes_file(tmp_path, monkeypatch):
    src = tmp_path / "pic.png"
    src.write_bytes(bytes(range(256)) * 10)
    locked, _ = lock_file(src)
    src.rename(tmp_path / "original.png")
    stub_games(monkeypatch, [True] * 5)
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: (tmp_path / "pic.png").exists(), timeout=5)
        await wait_for(pilot, lambda: not locked.exists())  # the .annoyed is consumed
        await pilot.pause(0.2)
        g = next(s for s in app.screen_stack if isinstance(s, GauntletScreen))
        assert g.gauntlet.done
    assert (tmp_path / "pic.png").read_bytes() == bytes(range(256)) * 10


async def test_gauntlet_fail_goes_back(tmp_path, monkeypatch):
    src = tmp_path / "a.txt"
    src.write_bytes(b"a")
    locked, _ = lock_file(src)
    stub_games(monkeypatch, [True, True, False] + [None] * 10)
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: any(
            isinstance(s, GauntletScreen) and s.failures == 1 for s in app.screen_stack))
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        g = next(s for s in app.screen_stack if isinstance(s, GauntletScreen))
        assert g.gauntlet.index == 1
        assert g.failures == 1
        assert app.screen.progress_label == "Game 2/5"


async def test_too_small_screen():
    app = make_app()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, TooSmallScreen)
        await pilot.resize_terminal(*SIZE)
        await wait_for(pilot, lambda: isinstance(app.screen, TermsScreen))


async def test_game_result_waits_while_covered(monkeypatch):
    """A game finishing under the too-small overlay must not pop the overlay."""
    from conftest import GameHarness

    class Plain(GameScreen):
        TITLE = "plain"

    class Cover(ModalScreen):
        pass

    app = GameHarness(Plain)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        game = app.screen
        app.push_screen(Cover())
        await pilot.pause()
        game.win()
        await pilot.pause()
        assert isinstance(app.screen, Cover)
        app.pop_screen()
        await pilot.pause(0.1)
    assert app.result is True


def test_clean_path():
    assert clean_path("  '/tmp/a b.txt' ") == Path("/tmp/a b.txt")
    assert clean_path('"/tmp/x"') == Path("/tmp/x")
    assert clean_path("/tmp/a\\ b.txt") == Path("/tmp/a b.txt")
    assert clean_path("~/x") == Path.home() / "x"


async def test_ctrl_d_sets_then_uses_master_key(tmp_path):
    from notcrypto import masterkey
    from notcrypto.app import MasterChoiceScreen, MasterKeyScreen
    from notcrypto.fileformat import lock_in_place

    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await pilot.press("ctrl+d")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))
        app.screen.query_one("#new-key", Input).value = "swordfish"
        app.screen.query_one("#confirm-key", Input).value = "swordfish"
        await click_when_ready(pilot, "#mk-save")
        await wait_for(pilot, lambda: masterkey.load_fingerprint() is not None)
        await pilot.press("escape")
        await wait_for(pilot, lambda: isinstance(app.screen, HomeScreen))

        src = tmp_path / "diary.txt"
        src.write_bytes(b"dear diary")
        locked = lock_in_place(src, master=masterkey.load_fingerprint())

        await pilot.press("ctrl+d")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))
        app.screen.query_one("#mk-path", Input).value = str(locked)
        app.screen.query_one("#mk-key", Input).value = "wrong key"
        await click_when_ready(pilot, "#mk-unlock")
        msg = app.screen.query_one("#mk-message", Static)
        await wait_for(pilot, lambda: "Wrong master key" in str(msg.content))
        assert locked.exists()
        app.screen.query_one("#mk-key", Input).value = "swordfish"
        await pilot.pause(0.5)  # Textual ignores a second press during the button's press animation
        await click_when_ready(pilot, "#mk-unlock")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterChoiceScreen), timeout=10)
        assert app.screen.query_one("#mk-skip", Button).disabled  # no game to skip on home
        await click_when_ready(pilot, "#mk-force")
        await wait_for(pilot, lambda: src.exists(), timeout=10)
    assert src.read_bytes() == b"dear diary" and not locked.exists()


async def test_master_key_screen_not_visible_on_home():
    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        labels = " ".join(str(b.label) for b in app.screen.query(Button))
        assert "master" not in labels.lower()


async def test_mismatched_new_keys_rejected():
    from notcrypto import masterkey
    from notcrypto.app import MasterKeyScreen

    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await pilot.press("ctrl+d")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))
        app.screen.query_one("#new-key", Input).value = "abcdef"
        app.screen.query_one("#confirm-key", Input).value = "abcdeg"
        await click_when_ready(pilot, "#mk-save")
        msg = app.screen.query_one("#mk-message", Static)
        await wait_for(pilot, lambda: "don't match" in str(msg.content))
    assert masterkey.load_fingerprint() is None



# --- Ctrl+D anywhere --------------------------------------------------------

def locked_with_master(tmp_path, key="swordfish"):
    from notcrypto import masterkey
    from notcrypto.fileformat import lock_in_place

    masterkey.set_master_key(key)
    src = tmp_path / "diary.txt"
    src.write_bytes(b"dear diary")
    return src, lock_in_place(src, master=masterkey.load_fingerprint())


async def enter_master_key(pilot, key):
    from notcrypto.app import MasterKeyScreen

    app = pilot.app
    await pilot.press("ctrl+d")
    await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))
    assert not app.screen.query("#mk-path")  # the games already know which file
    app.screen.query_one("#mk-key", Input).value = key
    await click_when_ready(pilot, "#mk-unlock")


async def test_ctrl_d_works_on_the_terms_screen():
    from notcrypto.app import MasterKeyScreen

    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await wait_for(pilot, lambda: isinstance(app.screen, TermsScreen))
        await pilot.press("ctrl+d")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))


async def test_ctrl_d_works_while_typing_in_a_box():
    from notcrypto.app import MasterKeyScreen

    app = make_app()
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await click_when_ready(pilot, "#lock")
        await wait_for(pilot, lambda: isinstance(app.screen, LockScreen))
        app.screen.query_one("#path", Input).focus()
        await pilot.pause(0.1)
        await pilot.press("ctrl+d")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterKeyScreen))


async def test_skip_level_during_the_games(tmp_path, monkeypatch):
    from notcrypto.app import MasterChoiceScreen

    src, locked = locked_with_master(tmp_path)
    stub_games(monkeypatch, [None] * 10)   # games that never end on their own
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        assert app.screen.progress_label == "Game 1/5"
        await enter_master_key(pilot, "swordfish")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterChoiceScreen), timeout=10)
        await click_when_ready(pilot, "#mk-skip")
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen)
                       and app.screen.progress_label == "Game 2/5", timeout=5)
        g = next(s for s in app.screen_stack if isinstance(s, GauntletScreen))
        assert g.failures == 0 and locked.exists()


async def test_force_decrypt_during_the_games(tmp_path, monkeypatch):
    from notcrypto.app import MasterChoiceScreen

    src, locked = locked_with_master(tmp_path)
    stub_games(monkeypatch, [None] * 10)
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        await enter_master_key(pilot, "swordfish")
        await wait_for(pilot, lambda: isinstance(app.screen, MasterChoiceScreen), timeout=10)
        await click_when_ready(pilot, "#mk-force")
        await wait_for(pilot, lambda: src.exists(), timeout=10)
        await wait_for(pilot, lambda: isinstance(app.screen, GauntletScreen))
        await pilot.pause(0.5)
        assert isinstance(app.screen, GauntletScreen)  # no more games start
        assert "diary.txt" in str(app.screen.query_one("#g-message", Static).content)
    assert src.read_bytes() == b"dear diary" and not locked.exists()


async def test_wrong_master_key_during_the_games(tmp_path, monkeypatch):
    from notcrypto.app import MasterKeyScreen

    src, locked = locked_with_master(tmp_path)
    stub_games(monkeypatch, [None] * 10)
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        await enter_master_key(pilot, "nope")
        msg = app.screen.query_one("#mk-message", Static)
        await wait_for(pilot, lambda: "Wrong master key" in str(msg.content), timeout=10)
        assert isinstance(app.screen, MasterKeyScreen)


async def test_game_clock_pauses_while_master_key_box_is_open(tmp_path, monkeypatch):
    src, locked = locked_with_master(tmp_path)

    class Timed(GameScreen):
        TITLE = "timed"
        TIME_LIMIT = 0.6

    for gid in GAME_IDS:
        monkeypatch.setitem(games.GAME_SCREENS, gid, Timed)
    app = make_app(start_path=locked)
    async with app.run_test(size=SIZE) as pilot:
        await get_to_home(pilot)
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        await pilot.press("ctrl+d")
        await pilot.pause(1.2)   # longer than the game's whole time limit
        await pilot.press("escape")
        await wait_for(pilot, lambda: isinstance(app.screen, GameScreen))
        g = next(s for s in app.screen_stack if isinstance(s, GauntletScreen))
        assert g.failures == 0
