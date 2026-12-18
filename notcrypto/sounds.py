"""NC101's sound effects, made from scratch with numpy: latches, bolts and bells to go with the
vault door. Each recipe returns samples of any loudness; render() cleans them up and sets it."""

from __future__ import annotations

from typing import Callable

import numpy as np

SAMPLE_RATE = 22_050
LOUDEST = 0.4
SOUNDS: dict[str, tuple[Callable[[], np.ndarray], float]] = {}   # name: (recipe, peak volume)


def _sound(name: str, peak: float):
    def keep(recipe):
        SOUNDS[name] = (recipe, peak)
        return recipe
    return keep


# Building blocks ------------------------------------------------------------------

def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE


def _band(x: np.ndarray, low: float, high: float) -> np.ndarray:
    """Keep roughly the frequencies between low and high, with soft edges."""
    f = np.maximum(np.fft.rfftfreq(len(x), 1 / SAMPLE_RATE), 1.0)
    shape = 1 / (1 + (low / f) ** 4) / (1 + (f / high) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * shape, len(x))


def _noise(seconds: float, low: float, high: float, decay: float, seed: int = 1) -> np.ndarray:
    """A puff of noise: short ones are clicks, long ones are whooshes and rumbles."""
    t = _t(seconds)
    n = _band(np.random.default_rng(seed).standard_normal(len(t)), low, high)
    return n / np.abs(n).max() * np.exp(-t / decay)


def _ring(seconds: float, freq: float, decay: float, partials=((1, 1.0),)) -> np.ndarray:
    """Something struck: each partial is (times the pitch, how loud); high ones die sooner."""
    t = _t(seconds)
    return sum(loud * np.sin(2 * np.pi * freq * k * t) * np.exp(-t * k ** 0.7 / decay)
               for k, loud in partials)


def _glide(seconds: float, start: float, end: float, decay: float) -> np.ndarray:
    """A tone sliding from one pitch to another."""
    t = _t(seconds)
    freq = start * (end / start) ** (t / seconds)
    return np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-t / decay)


def _mix(*parts: tuple[float, float, np.ndarray]) -> np.ndarray:
    """Lay sounds over each other. Each part is (start in seconds, volume, samples)."""
    out = np.zeros(max(int(at * SAMPLE_RATE) + len(s) for at, _v, s in parts))
    for at, volume, s in parts:
        i = int(at * SAMPLE_RATE)
        out[i:i + len(s)] += volume * s
    return out


BELL = ((1, 1.0), (2, 0.35), (3, 0.16), (4.2, 0.08))
METAL = ((1, 1.0), (2.76, 0.5), (5.4, 0.25))


def _latch(pitch: float, seed: int = 1) -> np.ndarray:
    return _mix((0, 1.0, _noise(0.03, 900, 5000, 0.004, seed)),
                (0, 0.7, _ring(0.05, pitch, 0.010, METAL)))


def _thunk(pitch: float, seed: int = 1) -> np.ndarray:
    return _mix((0, 1.0, _glide(0.22, pitch * 1.5, pitch, 0.05)),
                (0, 0.6, _noise(0.06, 300, 2500, 0.010, seed)))


def _tune(notes: list[tuple[float, float]], decay: float) -> np.ndarray:
    """Bell notes, as (start, pitch)."""
    return _mix(*((at, 1.0, _ring(decay * 4, freq, decay, BELL)) for at, freq in notes))


# Menus and pop-ups ----------------------------------------------------------------

@_sound("press", 0.20)
def _press():
    return _mix((0, 1.0, _latch(620)), (0.035, 0.5, _latch(820, 2)))


@_sound("tick", 0.17)
def _tick():
    return _latch(1300, 3)


@_sound("turn", 0.18)
def _turn():
    """Three notches of the dial, slowing down, like the one on screen."""
    return _mix(*((at, v, _latch(480, i)) for i, (at, v) in
                  enumerate(((0.02, 0.7), (0.10, 0.85), (0.23, 1.0)))))


@_sound("ready", 0.14)
def _ready():
    return _tune([(0, 659.3), (0.09, 987.8)], 0.11)


@_sound("notice", 0.15)
def _notice():
    return _tune([(0, 784.0), (0.12, 587.3)], 0.13)


@_sound("error", 0.17)
def _error():
    buzz = ((1, 1.0), (2, 0.5), (3, 0.4), (5, 0.2))
    return _mix((0, 1.0, _ring(0.2, 196, 0.07, buzz)), (0.13, 1.0, _ring(0.34, 147, 0.10, buzz)))


@_sound("locked", 0.32)
def _locked():
    """A bolt slides across and lands."""
    return _mix((0, 0.25, _noise(0.2, 700, 3000, 0.15, 4)), (0.17, 1.0, _thunk(170)),
                (0.17, 0.45, _ring(0.4, 410, 0.08, METAL)))


@_sound("unlocked", 0.30)
def _unlocked():
    """The bolt draws back, and the door is pleased for you."""
    chime = [(0.30 + i * 0.09, f) for i, f in enumerate((523.3, 659.3, 784.0, 1046.5))]
    return _mix((0, 0.9, _thunk(140)), (0.05, 0.2, _noise(0.2, 700, 3000, 0.15, 5)),
                (0, 0.6, _tune(chime, 0.28)))


# Every game -----------------------------------------------------------------------

@_sound("win", 0.22)
def _win():
    return _tune([(0, 523.3), (0.09, 659.3), (0.18, 784.0), (0.30, 1046.5)], 0.22)


@_sound("lose", 0.22)
def _lose():
    """Four notes of disappointment."""
    reed = ((1, 1.0), (2, 0.6), (3, 0.35), (4, 0.15))
    steps = ((0, 311.1, 0.09), (0.17, 293.7, 0.09), (0.34, 277.2, 0.09), (0.51, 261.6, 0.22))
    return _mix(*((at, 1.0, _ring(d * 4, f, d, reed)) for at, f, d in steps))


# Minesweeper ----------------------------------------------------------------------

@_sound("dig", 0.19)
def _dig():
    return _mix((0, 1.0, _noise(0.08, 300, 1800, 0.016, 6)), (0, 0.6, _ring(0.1, 210, 0.02)))


@_sound("patch", 0.21)
def _patch():
    """A whole area opening: a run of little digs."""
    return _mix(*((i * 0.032, 1 - i * 0.08, _mix((0, 0.8, _noise(0.06, 400, 2200, 0.012, 10 + i)),
                                                 (0, 0.6, _ring(0.1, 220 * 1.12 ** i, 0.02))))
                  for i in range(8)))


@_sound("flag", 0.17)
def _flag():
    return _mix((0, 0.5, _noise(0.02, 1000, 5000, 0.003, 7)), (0, 1.0, _glide(0.09, 520, 780, 0.03)))


@_sound("unflag", 0.15)
def _unflag():
    return _mix((0, 0.5, _noise(0.02, 1000, 5000, 0.003, 7)), (0, 1.0, _glide(0.09, 700, 440, 0.03)))


@_sound("boom", LOUDEST)
def _boom():
    return _mix((0, 0.7, _glide(0.9, 220, 60, 0.22)), (0, 1.3, _noise(1.6, 150, 1800, 0.35, 8)),
                (0, 0.5, _noise(0.2, 500, 5000, 0.04, 9)))


# Color by Number ------------------------------------------------------------------

@_sound("paint", 0.16)
def _paint():
    return _mix((0, 0.6, _noise(0.05, 500, 2600, 0.012, 11)), (0, 1.0, _glide(0.06, 330, 470, 0.018)))


@_sound("erase", 0.14)
def _erase():
    return _noise(0.09, 1400, 4500, 0.028, 12)


# Please Wait ----------------------------------------------------------------------

@_sound("grab", 0.20)
def _grab():
    return _thunk(170, 13)


@_sound("ratchet", 0.18)
def _ratchet():
    return _mix((0, 1.0, _latch(360, 14)), (0, 0.5, _ring(0.08, 180, 0.018)))


@_sound("slip", 0.24)
def _slip():
    """The needle gets away and slides back down."""
    return _mix((0, 0.7, _glide(0.42, 900, 190, 0.5)), (0.40, 1.0, _thunk(130, 15)))


# Lotería --------------------------------------------------------------------------

@_sound("flip", 0.16)
def _flip():
    return _mix((0, 0.6, _noise(0.09, 1500, 6000, 0.05, 16)), (0.07, 1.0, _noise(0.04, 900, 4500, 0.006, 17)))


@_sound("bean", 0.20)
def _bean():
    """A dry bean on cardboard: one knock and a tiny bounce."""
    knock = ((1, 1.0), (2.3, 0.4))
    return _mix((0, 1.0, _ring(0.06, 540, 0.010, knock)), (0, 0.4, _noise(0.02, 800, 4000, 0.003, 18)),
                (0.075, 0.35, _ring(0.05, 600, 0.008, knock)))


@_sound("nope", 0.13)
def _nope():
    return _mix((0, 1.0, _ring(0.1, 220, 0.025, ((1, 1.0), (2, 0.4)))),
                (0.09, 1.0, _ring(0.12, 185, 0.03, ((1, 1.0), (2, 0.4)))))


@_sound("shuffle", 0.24)
def _shuffle():
    riffle = [(i * 0.026 * (1 - i * 0.012), 0.5 + 0.5 * np.sin(np.pi * (i + 1) / 19),
               _noise(0.03, 1200, 5500, 0.005, 20 + i)) for i in range(18)]
    return _mix(*riffle, (0.46, 1.1, _noise(0.06, 400, 2500, 0.012, 40)))


# ----------------------------------------------------------------------------------

def render(name: str) -> np.ndarray:
    recipe, peak = SOUNDS[name]
    s = _band(recipe(), 45, 9000)
    edge = int(0.002 * SAMPLE_RATE)
    s[:edge] *= np.linspace(0, 1, edge)
    tail = min(len(s) // 4, int(0.03 * SAMPLE_RATE))
    s[-tail:] *= np.linspace(1, 0, tail)
    return (s / np.abs(s).max() * peak).astype(np.float32)
