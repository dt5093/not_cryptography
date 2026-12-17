"""Not-Cryptography 101: the app shell. Terms, a fake download, then lock or unlock."""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path
from time import monotonic

from textual import events, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Input, ProgressBar, Static

from notcrypto import desktop, games
from notcrypto.enigma import EnigmaSettings
from notcrypto.fileformat import (
    CorruptFileError,
    check_master,
    lock_in_place,
    read_annoyed,
    unlock_file,
    unlock_with_master,
)
from notcrypto.games.base import GameScreen
from notcrypto.gauntlet import new_gauntlet
from notcrypto.launcher import self_test
from notcrypto.masterkey import WrongMasterKey, load_fingerprint, set_master_key
from notcrypto.terms import DISAGREE_PROMPTS, PACK_NAMES, TERMS_TEXT

MIN_W, MIN_H = 100, 45

BANNER = """\
╭────────────────────────────────────────────────────────────╮
│                                                            │
│      ✿  Welcome to Not-Cryptography 101!  ✿                │
│                                                            │
│      Military-grade* file locking, powered by misery.      │
│      * the military in question is a toddler with a stick  │
│                                                            │
╰────────────────────────────────────────────────────────────╯"""

MASCOT = """\
      ╭───────╮
      │ ◕   ◕ │   "hiii!! i scramble files :3
      │   ▿   │    and then i make your friends
      ╰─┬───┬─╯    play games until they cry"
        ╵   ╵"""

GAME_NAMES = {
    "runaway": "Runaway Button",
    "colorbynumber": "Color by Number",
    "piano": "On-Screen Piano",
    "pleasewait": "Please Wait",
    "minesweeper": "Minesweeper",
}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def clean_path(raw: str) -> Path:
    """Accept paths typed, pasted, or drag-dropped into a terminal (quotes, escaped spaces, ~)."""
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        s = s[1:-1]
    s = s.replace("\\ ", " ")
    return Path(s).expanduser()


def key_sheet(settings: EnigmaSettings) -> str:
    plugs = "  ".join(f"{a:02X}/{b:02X}" for a, b in settings.plugboard[:8])
    more = len(settings.plugboard) - 8
    return (
        "── DAILY KEY SHEET (keep secret, or don't, it's in the file) ──\n"
        f"Walzenlage (rotors):      {' '.join(ROMAN[r] for r in settings.rotors)}\n"
        f"Ringstellung (rings):     {' '.join(f'{r:02X}' for r in settings.rings)}\n"
        f"Grundstellung (start):    {' '.join(f'{p:02X}' for p in settings.positions)}\n"
        f"Steckerverbindungen:      {plugs}  … +{more} more"
    )


class TooSmallScreen(ModalScreen[None]):
    DEFAULT_CSS = """
    TooSmallScreen { align: center middle; background: #1e1b2e; }
    #too-small { width: auto; height: auto; padding: 1 2; border: round #f6b8d1; color: #f6b8d1; }
    """

    def compose(self) -> ComposeResult:
        yield Static(
            f"(｡•́︿•̀｡)  This window is too smol.\n\n"
            f"Please make it at least {MIN_W}×{MIN_H} characters.\n"
            "The suffering needs room to breathe.",
            id="too-small",
        )


class TermsScreen(Screen[bool]):
    DEFAULT_CSS = """
    TermsScreen { align: center top; }
    #terms-title { width: 90; height: 3; content-align: center middle; text-style: bold; background: #f6b8d1; color: #2a2238; margin: 1 0 0 0; }
    #terms-scroll { width: 90; height: 1fr; border: round #c9b8f0; padding: 0 1; }
    #terms-buttons { width: 90; height: auto; align: center middle; margin: 1 0 0 0; }
    #terms-buttons Button { margin: 0 2; }
    #nag { width: 90; height: 2; text-align: center; color: #ffd166; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.disagreements = 0

    def compose(self) -> ComposeResult:
        yield Static("Before we begin, please read and agree to the following.", id="terms-title")
        with VerticalScroll(id="terms-scroll"):
            yield Static(TERMS_TEXT, id="terms-text")
        with Horizontal(id="terms-buttons"):
            yield Button("I agree", id="agree", variant="success", disabled=True)
            yield Button("I do not agree", id="disagree", variant="error")
        yield Static("Scroll to the very bottom to wake up the Agree button.", id="nag")

    def on_mount(self) -> None:
        self.watch(self.query_one("#terms-scroll"), "scroll_y", self._check_scroll, init=False)
        # Once laid out: if a giant terminal shows everything at once, there's nothing to scroll.
        self.set_timer(0.2, self._check_scroll)

    def _check_scroll(self, _value: float = 0) -> None:
        scroll = self.query_one("#terms-scroll", VerticalScroll)
        if scroll.size.height and scroll.scroll_y >= scroll.max_scroll_y - 1:
            self.query_one("#agree", Button).disabled = False

    def on_button_pressed(self, event: Button.Pressed) -> None:
        nag = self.query_one("#nag", Static)
        if event.button.id == "agree":
            self.dismiss(True)
        elif event.button.id == "disagree":
            if self.disagreements < len(DISAGREE_PROMPTS):
                event.button.label = DISAGREE_PROMPTS[self.disagreements]
                nag.update("Hmm. Take a moment to reconsider.")
                self.disagreements += 1
            else:
                self.dismiss(True)


class DownloadScreen(Screen[None]):
    DEFAULT_CSS = """
    DownloadScreen { align: center middle; }
    #dl-title { width: 70; text-align: center; text-style: bold; color: #f6b8d1; margin: 0 0 1 0; }
    #dl-bar { width: 70; }
    #dl-pack { width: 70; height: 2; text-align: center; color: #c9b8f0; margin: 1 0 0 0; }
    #dl-log { width: 70; height: 10; color: #7ee0c3; }
    """

    def compose(self) -> ComposeResult:
        with Center():
            yield Static("Downloading game packs…", id="dl-title")
        with Center():
            yield ProgressBar(total=100, show_eta=False, id="dl-bar")
        with Center():
            yield Static("", id="dl-pack")
        with Center():
            yield Static("", id="dl-log")

    def on_mount(self) -> None:
        fast = getattr(self.app, "fast", False)
        self._run = 0.3 if fast else 6.0
        self._stall = 0.1 if fast else 4.0
        self._t0 = monotonic()
        self._timer = self.set_interval(0.05, self._tick)

    def _tick(self) -> None:
        if self.app.screen is not self:  # covered by the too-small overlay: hold still
            self._t0 += 0.05
            return
        elapsed = monotonic() - self._t0
        progress = min(99.0, elapsed / self._run * 99)
        done_packs = min(len(PACK_NAMES), int(progress / 99 * len(PACK_NAMES)))
        self.query_one("#dl-bar", ProgressBar).update(progress=progress)
        self.query_one("#dl-log", Static).update(
            "\n".join(f"✓ {p}" for p in PACK_NAMES[:done_packs]))
        if progress < 99:
            self.query_one("#dl-pack", Static).update(
                f"Fetching {PACK_NAMES[min(done_packs, len(PACK_NAMES) - 1)]}…")
        elif elapsed < self._run + self._stall:
            self.query_one("#dl-pack", Static).update("Finalizing… (this is the slow part) (it's always the slow part)")
        else:
            self._timer.stop()
            self.query_one("#dl-bar", ProgressBar).update(progress=100)
            self.dismiss(None)


class HomeScreen(Screen[None]):
    DEFAULT_CSS = """
    HomeScreen { align: center middle; }
    #banner { width: auto; color: #f6b8d1; text-style: bold; }
    #mascot { width: auto; color: #7ee0c3; margin: 1 0; }
    #home-buttons { width: auto; height: auto; }
    #home-buttons Button { margin: 0 2; }
    """

    def compose(self) -> ComposeResult:
        with Center():
            yield Static(BANNER, id="banner")
        with Center():
            yield Static(MASCOT, id="mascot")
        with Center():
            with Horizontal(id="home-buttons"):
                yield Button("🔒 Lock a file", id="lock", variant="primary")
                yield Button("🔓 Unlock a file", id="unlock", variant="success")
                yield Button("Quit", id="quit", variant="error")

    def on_screen_resume(self) -> None:
        app = self.app
        if isinstance(app, NotCryptoApp) and app.start_path and not app._auto_opened:
            app._auto_opened = True
            app.push_screen(UnlockScreen(prefill=str(app.start_path), auto_start=True))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "lock":
            self.app.push_screen(LockScreen())
        elif event.button.id == "unlock":
            self.app.push_screen(UnlockScreen())
        elif event.button.id == "quit":
            self.app.exit()


class _PathScreen(Screen[None]):
    DEFAULT_CSS = """
    _PathScreen { align: center top; }
    .title { width: 90; height: 3; content-align: center middle; text-style: bold; background: #f6b8d1; color: #2a2238; margin: 2 0 1 0; }
    .hint { width: 90; color: #c9b8f0; }
    #path { width: 90; }
    .row { width: 90; height: auto; margin: 1 0; }
    .row Button { margin: 0 2 0 0; }
    #message { width: 90; height: auto; color: #ffd166; }
    #keysheet { width: 90; height: auto; color: #7ee0c3; margin: 1 0; }
    """

    def show(self, message: str) -> None:
        self.query_one("#message", Static).update(message)


class LockScreen(_PathScreen):
    def compose(self) -> ComposeResult:
        with Center():
            yield Static("🔒 Lock a file", classes="title")
        with Center():
            yield Static("Type or paste the path to a file (you can drag it into the terminal):",
                         classes="hint")
        with Center():
            yield Input(placeholder="/path/to/your/file", id="path")
        with Center():
            with Horizontal(classes="row"):
                yield Button("Lock it", id="do-lock", variant="primary")
                yield Button("Back", id="back")
        with Center():
            yield Static("", id="message")
        with Center():
            yield Static("", id="keysheet")

    def on_input_submitted(self) -> None:
        self._start()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "do-lock":
            self._start()
        elif event.button.id == "back":
            self.dismiss(None)

    def _start(self) -> None:
        path = clean_path(self.query_one("#path", Input).value)
        if not path.is_file():
            self.show(f"Can't find a file at {path}. (Folders don't count.)")
            return
        self.show("Spinning the rotors…")
        self._lock(path)

    @work(thread=True, exclusive=True)
    def _lock(self, path: Path) -> None:
        try:
            dest = lock_in_place(path, master=load_fingerprint())
            settings = read_annoyed(dest).settings
        except (OSError, ValueError, CorruptFileError) as e:
            self.app.call_from_thread(self.show, f"Couldn't lock it: {getattr(e, 'strerror', None) or e}")
            return
        self.app.call_from_thread(self._done, dest, settings)

    def _done(self, dest: Path, settings: EnigmaSettings) -> None:
        self.show(f"Locked! 🎉  Your file is now:\n{dest}\n\n"
                  "(The original was replaced. Hope you meant that.)")
        self.query_one("#keysheet", Static).update(key_sheet(settings))


class UnlockScreen(_PathScreen):
    def __init__(self, prefill: str = "", auto_start: bool = False) -> None:
        super().__init__()
        self.prefill = prefill
        self.auto_start = auto_start

    def compose(self) -> ComposeResult:
        with Center():
            yield Static("🔓 Unlock a file", classes="title")
        with Center():
            yield Static("Path to the .annoyed file:", classes="hint")
        with Center():
            yield Input(value=self.prefill, placeholder="/path/to/file.annoyed", id="path")
        with Center():
            with Horizontal(classes="row"):
                yield Button("Begin suffering", id="do-unlock", variant="success")
                yield Button("Back", id="back")
        with Center():
            yield Static("Five games. Random order. Lose one and you go back one.", id="message")

    def on_mount(self) -> None:
        if self.auto_start:
            self._start()

    def on_input_submitted(self) -> None:
        self._start()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "do-unlock":
            self._start()
        elif event.button.id == "back":
            self.dismiss(None)

    def _start(self) -> None:
        path = clean_path(self.query_one("#path", Input).value)
        self.show("Checking the file…")
        self._check(path)

    @work(thread=True, exclusive=True)
    def _check(self, path: Path) -> None:
        try:
            read_annoyed(path)
        except CorruptFileError as e:
            self.app.call_from_thread(self.show, str(e))
            return
        self.app.call_from_thread(self._begin, path)

    def _begin(self, path: Path) -> None:
        app = self.app
        rng = app.rng if isinstance(app, NotCryptoApp) else random.Random()
        fast = app.fast if isinstance(app, NotCryptoApp) else False
        self.show("Five games. Random order. Lose one and you go back one.")
        app.push_screen(GauntletScreen(path, rng=rng, fast=fast))


class MasterKeyScreen(ModalScreen[None]):
    """The secret door, opened with Ctrl+D from anywhere.

    The first time (outside the games) it sets your master key. After that, the right key
    offers "Skip level" (during the games) or "Force de-encrypt".
    """

    BINDINGS = [("escape", "close", "")]
    DEFAULT_CSS = """
    MasterKeyScreen { align: center middle; background: #1e1b2e 90%; }
    #mk-box { width: 70; height: auto; border: heavy #ffd166; padding: 1 2; background: #2a2440; }
    #mk-box Input { margin: 0 0 1 0; }
    #mk-title { text-style: bold; color: #ffd166; margin: 0 0 1 0; }
    #mk-message { color: #f6b8d1; height: auto; margin: 1 0 0 0; }
    """

    def __init__(self, gauntlet: "GauntletScreen | None" = None) -> None:
        super().__init__()
        self.gauntlet = gauntlet

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="mk-box"):
            if self.gauntlet is not None:
                yield Static(f"🗝  Master key for {self.gauntlet.path.name}", id="mk-title")
                yield Input(placeholder="master key", password=True, id="mk-key")
                yield Button("Unlock", id="mk-unlock", variant="warning")
            elif load_fingerprint() is not None:
                yield Static("🗝  Master key", id="mk-title")
                yield Input(placeholder="/path/to/file.annoyed", id="mk-path")
                yield Input(placeholder="master key", password=True, id="mk-key")
                yield Button("Unlock", id="mk-unlock", variant="warning")
            else:
                yield Static("🗝  Set your master key (it will open every file you lock from now on)",
                             id="mk-title")
                yield Input(placeholder="new master key", password=True, id="new-key")
                yield Input(placeholder="type it again", password=True, id="confirm-key")
                yield Button("Save", id="mk-save", variant="warning")
            yield Static("Esc to close.", id="mk-message")

    def show(self, message: str) -> None:
        self.query_one("#mk-message", Static).update(message)

    def action_close(self) -> None:
        self.dismiss(None)

    def _target(self) -> Path:
        if self.gauntlet is not None:
            return self.gauntlet.path
        return clean_path(self.query_one("#mk-path", Input).value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "mk-key":
            self.query_one("#mk-unlock", Button).press()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "mk-save":
            new = self.query_one("#new-key", Input).value
            if new != self.query_one("#confirm-key", Input).value:
                self.show("Those don't match. Try again.")
                return
            try:
                set_master_key(new)
            except ValueError as e:
                self.show(str(e))
                return
            self.show("Saved. Files you lock from now on will open with this key. Esc to close.")
        elif event.button.id == "mk-unlock":
            self.show("Checking…")
            self._check(self._target(), self.query_one("#mk-key", Input).value)

    @work(thread=True, exclusive=True)
    def _check(self, path: Path, key: str) -> None:
        try:
            check_master(path, key)
        except (WrongMasterKey, CorruptFileError) as e:
            self.app.call_from_thread(self.show, str(e))
            return
        except OSError as e:
            self.app.call_from_thread(self.show, f"Couldn't open it: {e.strerror or e}")
            return
        self.app.call_from_thread(self._ask, path, key)

    def _current_game(self) -> "GameScreen | None":
        return next((s for s in reversed(self.app.screen_stack) if isinstance(s, GameScreen)), None)

    def _ask(self, path: Path, key: str) -> None:
        self.show("Key accepted.")
        can_skip = self.gauntlet is not None and self._current_game() is not None
        self.app.push_screen(MasterChoiceScreen(can_skip),
                             lambda choice: self._chosen(choice, path, key))

    def _chosen(self, choice: str | None, path: Path, key: str) -> None:
        if choice == "skip":
            game = self._current_game()
            self.dismiss(None)
            if game is not None:
                game.win()  # waits politely until this box has closed
        elif choice == "force":
            self.show("Force de-encrypting…")
            self._force(path, key)

    @work(thread=True, exclusive=True)
    def _force(self, path: Path, key: str) -> None:
        try:
            out = unlock_with_master(path, key)
        except (WrongMasterKey, CorruptFileError) as e:
            self.app.call_from_thread(self.show, str(e))
            return
        except OSError as e:
            self.app.call_from_thread(self.show, f"Couldn't unlock it: {e.strerror or e}")
            return
        self.app.call_from_thread(self._forced, out)

    def _forced(self, out: Path) -> None:
        if self.gauntlet is not None:
            self.gauntlet.force_finish(out)  # closes this box and the game
        else:
            self.show(f"Unlocked, no games needed. 😎\n{out}")


class MasterChoiceScreen(ModalScreen[str | None]):
    """What the master key does: skip this game, or open the file right now."""

    BINDINGS = [("escape", "cancel", "")]
    DEFAULT_CSS = """
    MasterChoiceScreen { align: center middle; background: #1e1b2e 60%; }
    #mc-box { width: 56; height: auto; border: heavy #7ee0c3; padding: 1 2; background: #2a2440; }
    #mc-title { width: 100%; text-align: center; text-style: bold; color: #7ee0c3; margin: 0 0 1 0; }
    #mc-buttons { width: 100%; height: auto; align: center middle; }
    #mc-buttons Button { margin: 0 1; }
    """

    def __init__(self, can_skip: bool) -> None:
        super().__init__()
        self.can_skip = can_skip

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="mc-box"):
            yield Static("🗝  Master key accepted. Now what?", id="mc-title")
            with Horizontal(id="mc-buttons"):
                yield Button("Skip level", id="mk-skip", variant="primary", disabled=not self.can_skip)
                yield Button("Force de-encrypt", id="mk-force", variant="warning")

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss({"mk-skip": "skip", "mk-force": "force"}.get(event.button.id))


class GauntletScreen(Screen[None]):
    DEFAULT_CSS = """
    GauntletScreen { align: center middle; }
    #g-title { width: 80; text-align: center; text-style: bold; color: #f6b8d1; }
    #g-status { width: 80; height: 3; text-align: center; color: #c9b8f0; margin: 1 0; }
    #g-message { width: 80; height: auto; text-align: center; color: #ffd166; }
    #g-home { margin: 1 0 0 0; }
    """

    def __init__(self, path: Path, rng: random.Random, fast: bool = False) -> None:
        super().__init__()
        self.path = path
        self.gauntlet = new_gauntlet(rng)
        self.failures = 0
        self.delay = 0.05 if fast else 2.0
        self.forced = False

    @property
    def finished(self) -> bool:
        return self.forced or self.gauntlet.done

    def force_finish(self, out: Path) -> None:
        """The master key opened the file: close everything above us and say so."""
        self.forced = True
        while self.app.screen is not self and len(self.app.screen_stack) > 1:
            top = self.app.screen
            if isinstance(top, GameScreen):
                top._finished = True
            self.app.pop_screen()
        self.query_one("#g-status", Static).update("Master key used. The games have been skipped.")
        self._finished_message(f"🔓 FORCE DE-ENCRYPTED 🔓\n\nYour file is at:\n{out}")

    def compose(self) -> ComposeResult:
        with Center():
            yield Static("⚔  THE GAUNTLET  ⚔", id="g-title")
        with Center():
            yield Static("", id="g-status")
        with Center():
            yield Static("", id="g-message")
        with Center():
            yield Button("Back to home", id="g-home", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#g-home").display = False
        self._announce("Get ready…")
        self.set_timer(self.delay, self._start_next)

    def _announce(self, message: str) -> None:
        n, total = self.gauntlet.progress
        name = GAME_NAMES.get(self.gauntlet.current, "?") if not self.gauntlet.done else "-"
        self.query_one("#g-status", Static).update(
            f"Game {n}/{total}: {name}\nFailures so far: {self.failures}")
        self.query_one("#g-message", Static).update(message)

    def _start_next(self) -> None:
        if self.forced:
            return
        if self.app.screen is not self:  # wait for the too-small overlay to go away
            self.set_timer(0.5, self._start_next)
            return
        n, total = self.gauntlet.progress
        screen_cls = games.GAME_SCREENS[self.gauntlet.current]
        self.app.push_screen(screen_cls(progress_label=f"Game {n}/{total}"), self._on_result)

    def _on_result(self, won: bool | None) -> None:
        if self.forced:
            return
        lost_name = GAME_NAMES.get(self.gauntlet.current, "that")
        if won:
            self.gauntlet.win()
            message = "Nice. Don't get cocky."
        else:
            self.gauntlet.fail()
            self.failures += 1
            message = f"You lost {lost_name}. Back you go."
        if self.gauntlet.done:
            self.query_one("#g-status", Static).update(
                f"All five games beaten!\nFailures along the way: {self.failures}")
            self.query_one("#g-message", Static).update("Running the Enigma backwards…")
            self._unlock()
            return
        self._announce(message)
        self.set_timer(self.delay, self._start_next)

    @work(thread=True, exclusive=True)
    def _unlock(self) -> None:
        try:
            out = unlock_file(self.path, remove_locked=True)
            message = f"🎉 UNLOCKED 🎉\n\nYour file is at:\n{out}"
        except (CorruptFileError, OSError) as e:
            message = f"After all that, the file is broken: {e}"
        self.app.call_from_thread(self._finished_message, message)

    def _finished_message(self, message: str) -> None:
        self.query_one("#g-message", Static).update(message)
        self.query_one("#g-home").display = True

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "g-home":
            app = self.app
            while not isinstance(app.screen, HomeScreen) and len(app.screen_stack) > 1:
                app.pop_screen()


class NotCryptoApp(App[None]):
    TITLE = "Not-Cryptography 101"
    ENABLE_COMMAND_PALETTE = False
    # The secret master key door: works on every screen, even while typing in a box.
    BINDINGS = [Binding("ctrl+d", "master_key", show=False, priority=True)]

    def action_master_key(self) -> None:
        if isinstance(self.screen, (MasterKeyScreen, MasterChoiceScreen)):
            return
        gauntlet = next((s for s in reversed(self.screen_stack)
                         if isinstance(s, GauntletScreen) and not s.finished), None)
        self.push_screen(MasterKeyScreen(gauntlet))
    CSS = """
    Screen { background: #1e1b2e; }
    Button { border: none; }
    """

    def __init__(self, start_path: Path | None = None, rng: random.Random | None = None,
                 fast: bool = False) -> None:
        super().__init__()
        self.start_path = start_path
        self.rng = rng or random.Random()
        self.fast = fast
        self._auto_opened = False

    def on_mount(self) -> None:
        # Terms -> fake download -> home, every launch.
        self.push_screen(TermsScreen(), lambda _: self.push_screen(
            DownloadScreen(), lambda _: self.push_screen(HomeScreen())))
        self._check_size(self.size)

    def on_resize(self, event: events.Resize) -> None:
        self._check_size(event.size)

    def _check_size(self, size) -> None:
        small = size.width < MIN_W or size.height < MIN_H
        showing = isinstance(self.screen, TooSmallScreen)
        if small and not showing:
            self.push_screen(TooSmallScreen())
        elif not small and showing:
            self.pop_screen()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Not-Cryptography 101: lock files with misery.")
    parser.add_argument("file", nargs="?", help="an .annoyed file to unlock")
    parser.add_argument("--self-test", action="store_true", help="check the install and exit")
    parser.add_argument("--lock-in-place", nargs="+", metavar="FILE",
                        help="instantly replace files with locked .annoyed versions")
    parser.add_argument("--open", metavar="FILE",
                        help="ask whether to de-encrypt an .annoyed file (double-click handler)")
    parser.add_argument("--terminal", action="store_true",
                        help="open the game in a new Terminal window if not already in one")
    parser.add_argument("--install-integration", action="store_true",
                        help="add the right-click menu and .annoyed file association")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    from notcrypto import integration

    if args.install_integration:
        print(integration.install())
        return 0
    integration.ensure_installed()  # first run from a new location: add right-click + double-click
    if args.lock_in_place:
        return _lock_in_place_cli([clean_path(f) for f in args.lock_in_place])
    if args.open:
        path = clean_path(args.open)
        if desktop.ask_decrypt(path.name):
            desktop.start_unlock(path)
        return 0
    if args.terminal and not sys.stdin.isatty():  # launched from NC101.app: get a window
        desktop.open_in_terminal([str(clean_path(args.file))] if args.file else [])
        return 0

    desktop.run_here(clean_path(args.file) if args.file else None)
    return 0


def _lock_in_place_cli(paths: list[Path]) -> int:
    master = load_fingerprint()
    locked, failed = [], []
    for p in paths:
        try:
            locked.append(lock_in_place(p, master=master))
        except Exception as e:  # report every file, keep going
            failed.append(f"{p.name}: {e}")
    if failed:
        desktop.notify("NC101 couldn't lock everything", "\n".join(failed), error=True)
        return 1
    what = locked[0].name if len(locked) == 1 else f"{len(locked)} files"
    desktop.notify("Locked with NC101 🔒", f"Encrypted {what}. Good luck to whoever opens it.")
    return 0
