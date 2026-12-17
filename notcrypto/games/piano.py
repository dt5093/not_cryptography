"""On-Screen Piano: play the mystery tune. The hint will not help. A wrong note starts you over."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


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


_LETTER_FOR = {note: letter for letter, note in KEYMAP.items()}


def key_letters(notes: list[str]) -> str:
    """The keyboard letters that play these notes, e.g. "A A G G"."""
    return " ".join(_LETTER_FOR[n].upper() for n in notes)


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
