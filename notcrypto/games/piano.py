"""On-Screen Piano: play the mystery tune. The hint will not help. A wrong note starts you over."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.widgets import Static

from notcrypto import audio
from notcrypto.games.base import GameScreen

KEYMAP: dict[str, str] = {
    "a": "C4", "w": "C#4", "s": "D4", "e": "D#4", "d": "E4", "f": "F4", "t": "F#4",
    "g": "G4", "y": "G#4", "h": "A4", "u": "A#4", "j": "B4", "k": "C5", "o": "C#5",
    "l": "D5", "p": "D#5", ";": "E5",
}
_SEMITONES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7,
              "G#": 8, "A": 9, "A#": 10, "B": 11}


def note_freq(note: str) -> float:
    name, octave = note[:-1], int(note[-1])
    midi = 12 * (octave + 1) + _SEMITONES[name]
    return 440.0 * 2 ** ((midi - 69) / 12)


@dataclass
class Melody:
    name: str
    notes: list[str]
    hint: str


MELODIES: list[Melody] = [
    Melody("Ode to Joy",
           "E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 E4 D4 D4".split(),
           "Composed by a man who could not hear it. Sung by choirs about the sparks of gods. "
           "Only the bit everyone whistles, and it ends unresolved, like you."),
    Melody("Twinkle Twinkle Little Star",
           "C4 C4 G4 G4 A4 A4 G4".split(),
           "You learned your letters to this. A small, distant ball of plasma wonders about itself. "
           "Stop before the diamond."),
    Melody("Mary Had a Little Lamb",
           "E4 D4 C4 D4 E4 E4 E4".split(),
           "A woman owned livestock of questionable hygiene. It followed her to an institution "
           "of learning, which was against the rules. Just the owning part."),
    Melody("Frère Jacques",
           "C4 D4 E4 C4 C4 D4 E4 C4".split(),
           "A sibling of the cloth oversleeps. Bells are involved, eventually. "
           "Only the question, asked twice."),
    Melody("Jingle Bells",
           "E4 E4 E4 E4 E4 E4 E4 G4 C4 D4 E4".split(),
           "Written for one holiday, stolen by another. A single horse pulls an open vehicle. "
           "Only the noisy part, all the way to the end of the first 'way'."),
]

PressResult = Literal["ok", "wrong", "done"]


class PianoModel:
    def __init__(self, melody: Melody) -> None:
        self.melody = melody
        self.progress = 0

    def press(self, note: str) -> PressResult:
        if note != self.melody.notes[self.progress]:
            self.progress = 0
            return "wrong"
        self.progress += 1
        if self.progress == len(self.melody.notes):
            return "done"
        return "ok"


_WHITE = ["a", "s", "d", "f", "g", "h", "j", "k", "l", ";"]
_BLACK_AFTER = {"a": "w", "s": "e", "f": "t", "g": "y", "h": "u", "k": "o", "l": "p"}
_BOOT_LINES = [
    "Locating keyboard...",
    "Keyboard located (it was under the couch).",
    "Tuning 17 keys by ear. We do not have ears.",
    "Loading cryptic_hint.dat...",
    "Keyboard ready. Good luck. You'll need it.",
]


def render_piano(lit: str | None) -> Text:
    text = Text()
    # Black keys row
    for i, wk in enumerate(_WHITE):
        bk = _BLACK_AFTER.get(wk)
        text.append("   " if i == 0 else "")
        if bk:
            style = "bold #1e1b2e on #ffd166" if lit == bk else "bold white on #2a2238"
            text.append(f" {bk.upper()} ", style)
            text.append(" ")
        else:
            text.append("    ")
    text.append("\n")
    for row in range(3):
        for wk in _WHITE:
            style = "bold #1e1b2e on #f6b8d1" if lit == wk else "#1e1b2e on #f4f0ff"
            label = f" {wk.upper()} " if row == 2 else "   "
            text.append(label, style)
            text.append(" ")
        text.append("\n")
    return text


class PianoScreen(GameScreen):
    TITLE = "On-Screen Piano"
    INSTRUCTIONS = "Play the mystery melody with your keyboard. One wrong note and it's from the top."
    TIME_LIMIT = 180
    BOOT_SECONDS = 2.0

    DEFAULT_CSS = """
    #boot { height: 6; width: 70; color: #7ee0c3; margin: 1 0; }
    #hint { width: 80; height: auto; color: #ffd166; margin: 1 0; text-align: center; }
    #keys { width: auto; height: 5; margin: 1 0; }
    #status { width: 80; height: 2; text-align: center; }
    """

    def __init__(self, melody: Melody | None = None, rng: random.Random | None = None,
                 **kwargs) -> None:
        super().__init__(**kwargs)
        self.model = PianoModel(melody or (rng or random.Random()).choice(MELODIES))
        self.booted = False
        self._boot_step = 0

    def compose_game(self) -> ComposeResult:
        yield Static("", id="boot")
        yield Static("", id="hint")
        yield Static(render_piano(None), id="keys")
        yield Static("", id="status")

    def on_mount(self) -> None:
        super().on_mount()
        if self.BOOT_SECONDS <= 0:
            self._finish_boot()
        else:
            self.set_timer(self.BOOT_SECONDS / len(_BOOT_LINES), self._boot_tick)

    def _boot_tick(self) -> None:
        self._boot_step += 1
        self.query_one("#boot", Static).update("\n".join(_BOOT_LINES[: self._boot_step]))
        if self._boot_step >= len(_BOOT_LINES):
            self._finish_boot()
        else:
            self.set_timer(self.BOOT_SECONDS / len(_BOOT_LINES), self._boot_tick)

    def _finish_boot(self) -> None:
        self.booted = True
        self.query_one("#hint", Static).update(f"Hint: {self.model.melody.hint}")
        self._update_status("")

    def _update_status(self, message: str) -> None:
        total = len(self.model.melody.notes)
        dots = "●" * self.model.progress + "○" * (total - self.model.progress)
        self.query_one("#status", Static).update(f"{dots}\n{message}")

    def _unlight(self) -> None:
        if self.is_mounted and not self._finished:
            self.query_one("#keys", Static).update(render_piano(None))

    def on_key(self, event: events.Key) -> None:
        key = event.character
        if not self.booted or key not in KEYMAP:
            return
        event.stop()
        note = KEYMAP[key]
        audio.play_tone(note_freq(note))
        self.query_one("#keys", Static).update(render_piano(key))
        self.set_timer(0.2, self._unlight)
        result = self.model.press(note)
        if result == "done":
            self.win()
        elif result == "wrong":
            self._update_status("✗ Wrong. From the top.")
        else:
            self._update_status(note)
