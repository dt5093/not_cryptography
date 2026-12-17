"""Compose and render NC101's mariachi loop for Lotería: assets/music/loteria.wav.

An original 16-bar tune in 6/8 (G major), played by a little synthesized mariachi:
two trumpets in thirds, a violin doubling the melody an octave up, a guitarrón on the
bass and a vihuela strumming the off-beats. Deterministic: same file every run.

    python scripts/make_music.py
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 22_050
EIGHTH = 1.0 / 6  # dotted quarter = 120 bpm, so one 6/8 bar lasts a second
BARS = 16
OUT = Path(__file__).resolve().parent.parent / "assets" / "music" / "loteria.wav"

# MIDI note numbers for G major.
G3, A3, B3, C4, D4, E4, Fs4, G4, A4, B4 = 55, 57, 59, 60, 62, 64, 66, 67, 69, 71
C5, D5, E5, Fs5, G5, A5, B5 = 72, 74, 76, 78, 79, 81, 83
R = None  # rest

# (melody notes as (pitch, eighths), chord) per bar. Each bar adds up to 6 eighths.
SONG: list[tuple[list[tuple[int | None, int]], str]] = [
    ([(D5, 2), (B4, 1), (D5, 2), (G5, 1)], "G"),
    ([(Fs5, 1), (G5, 1), (A5, 1), (G5, 2), (D5, 1)], "G"),
    ([(C5, 2), (A4, 1), (C5, 2), (Fs5, 1)], "D7"),
    ([(E5, 1), (Fs5, 1), (G5, 1), (Fs5, 2), (C5, 1)], "D7"),
    ([(A4, 2), (Fs4, 1), (A4, 2), (D5, 1)], "D7"),
    ([(C5, 1), (B4, 1), (A4, 1), (C5, 3)], "D7"),
    ([(B4, 2), (D5, 1), (G5, 3)], "G"),
    ([(R, 3), (D5, 1), (E5, 1), (Fs5, 1)], "G"),
    ([(G5, 3), (D5, 3)], "G"),
    ([(B5, 2), (A5, 1), (G5, 3)], "G"),
    ([(E5, 2), (G5, 1), (E5, 2), (C5, 1)], "C"),
    ([(G5, 1), (Fs5, 1), (E5, 1), (C5, 3)], "C"),
    ([(Fs5, 2), (E5, 1), (D5, 2), (C5, 1)], "D7"),
    ([(A4, 1), (C5, 1), (Fs5, 1), (E5, 2), (D5, 1)], "D7"),
    ([(B4, 3), (G4, 3)], "G"),
    ([(G4, 3), (R, 3)], "G"),
]

CHORDS = {  # (bass root, bass fifth, vihuela voicing)
    "G": (43, 50, [G3, B3, D4, G4]),
    "C": (48, 43, [G3, C4, E4, G4]),
    "D7": (38, 45, [Fs4 - 12, C4, D4, Fs4]),
}
SCALE = [0, 2, 4, 5, 7, 9, 11]  # G major, relative to G


def freq(midi: int) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def third_below(midi: int) -> int:
    """The diatonic third below in G major (for the second trumpet)."""
    octave, pc = divmod(midi - 67, 12)
    i = SCALE.index(pc) if pc in SCALE else 0
    j = i - 2
    return 67 + 12 * (octave + (j < 0 and -1 or 0)) + SCALE[j % 7]


def envelope(n: int, attack: float, release: float) -> np.ndarray:
    env = np.ones(n)
    a, r = int(attack * SR), int(release * SR)
    if a:
        env[:a] = np.linspace(0, 1, a)
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    return env


def brass(f: float, dur: float) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.25, 0, 1)
    phase = 2 * np.pi * f * np.cumsum(vib) / SR
    bright = np.clip(t / 0.06, 0.3, 1)  # the blat at the start of a brass note
    wave_ = sum((bright ** (k / 3)) * np.sin(k * phase) / k for k in range(1, 9))
    return wave_ * envelope(n, 0.02, 0.05)


def violin(f: float, dur: float) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.006 * np.sin(2 * np.pi * 6.2 * t)
    phase = 2 * np.pi * f * np.cumsum(vib) / SR
    wave_ = sum(np.sin(k * phase) / k ** 1.3 for k in range(1, 7))
    return wave_ * envelope(n, 0.05, 0.06)


def pluck(f: float, dur: float, rng: np.random.Generator, damp: float) -> np.ndarray:
    """Karplus-Strong plucked string."""
    n = int(dur * SR)
    period = max(2, int(SR / f))
    buf = rng.uniform(-1, 1, period)
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = damp * 0.5 * (buf[i % period] + buf[(i + 1) % period])
    return out


def render() -> np.ndarray:
    rng = np.random.default_rng(1810)
    total = int(BARS * 6 * EIGHTH * SR)
    mix = np.zeros(total + SR)  # a second of tail, folded back for a seamless loop

    def add(sig: np.ndarray, start_s: float, gain: float) -> None:
        i = int(start_s * SR)
        mix[i:i + len(sig)] += gain * sig[: len(mix) - i]

    for bar, (notes, chord) in enumerate(SONG):
        bar_t = bar * 6 * EIGHTH
        # Melody: two trumpets in thirds, a violin an octave up.
        t = bar_t
        for pitch, eighths in notes:
            dur = eighths * EIGHTH
            if pitch is not None:
                add(brass(freq(pitch), dur * 0.92), t, 0.30)
                add(brass(freq(third_below(pitch)), dur * 0.92), t, 0.20)
                add(violin(freq(pitch + 12), dur * 0.95), t, 0.10)
            t += dur
        root, fifth, voicing = CHORDS[chord]
        # Guitarrón on beats 1 and 4.
        add(pluck(freq(root), 0.45, rng, 0.996), bar_t, 0.55)
        add(pluck(freq(fifth), 0.45, rng, 0.996), bar_t + 3 * EIGHTH, 0.45)
        # Vihuela strums on the off-beats (eighths 2, 3, 5, 6), strings 8 ms apart.
        for e in (1, 2, 4, 5):
            for k, note in enumerate(voicing):
                add(pluck(freq(note), 0.18, rng, 0.985), bar_t + e * EIGHTH + k * 0.008, 0.10)

    loop = mix[:total].copy()
    loop[: len(mix) - total] += mix[total:]  # fold the tail onto the start
    return loop / np.abs(loop).max() * 0.85


def write(samples: np.ndarray, path: Path = OUT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((samples * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    write(render())
    print(f"wrote {OUT} ({BARS} bars, {BARS * 6 * EIGHTH:.0f} s)")
