"""Turn nine recordings of a Steinway grand into the piano game's 17 keys: assets/piano/*.wav.

The recordings come from the Versilian Community Sample Library (CC0):
https://github.com/sgossner/VCSL, folder "Chordophones/Zithers/Grand Piano, Steinway B/Sus",
files JHPiano_Sus_Close_<note>_vl3_rr1.wav. Save them in one folder as C4.wav, D4.wav, E4.wav,
Fs4.wav, Gs4.wav, As4.wav, C5.wav, D5.wav and E5.wav ("s" for sharp), then:

    python scripts/make_piano.py FOLDER

Keys without their own recording use the one a half step below, sped up by a half step.
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

SR = 22_050
SECONDS = 2.5
FADE = 0.7      # seconds of fade at the end
LOUDNESS = 0.09  # RMS of the first half second
OUT = Path(__file__).resolve().parent.parent / "assets" / "piano"
RECORDED = ["C4", "D4", "E4", "Fs4", "Gs4", "As4", "C5", "D5", "E5"]
BORROWED = {"Cs4": "C4", "Ds4": "D4", "F4": "E4", "G4": "Fs4", "A4": "Gs4", "B4": "As4",
            "Cs5": "C5", "Ds5": "D5"}


def read(path: Path) -> tuple[np.ndarray, int]:
    """A 16- or 24-bit WAV as mono floats."""
    with wave.open(str(path)) as w:
        raw, width = w.readframes(w.getnframes()), w.getsampwidth()
        channels, rate = w.getnchannels(), w.getframerate()
    if width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        x = (b[:, 0].astype(np.int32) << 8 | b[:, 1].astype(np.int32) << 16
             | b[:, 2].astype(np.int32) << 24) / 2 ** 31
    elif width == 2:
        x = np.frombuffer(raw, "<i2") / 2 ** 15
    else:
        raise ValueError(f"{path}: {8 * width}-bit WAV files aren't supported")
    return x.reshape(-1, channels).mean(axis=1), rate


def resample(x: np.ndarray, factor: float) -> np.ndarray:
    """x at factor times as many samples, with everything that no longer fits filtered out."""
    n = round(len(x) * factor)
    spectrum = np.fft.rfft(x)
    out = np.zeros(n // 2 + 1, complex)
    k = min(len(out), len(spectrum))
    out[:k] = spectrum[:k]
    return np.fft.irfft(out, n) * n / len(x)


def make_key(x: np.ndarray, rate: int, half_steps: int) -> np.ndarray:
    start = np.nonzero(np.abs(x) > 0.03 * np.abs(x).max())[0][0] - int(0.003 * rate)
    x = x[max(0, start):][:int((SECONDS + 1) * 1.1 * rate)]
    y = resample(x, SR / rate / 2 ** (half_steps / 12))[:int(SECONDS * SR)]
    y[:40] *= np.linspace(0, 1, 40)
    fade = int(FADE * SR)
    y[-fade:] *= np.linspace(1, 0, fade) ** 2
    return y * LOUDNESS / np.sqrt(np.mean(y[:SR // 2] ** 2))


def main(folder: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    keys = {n: (n, 0) for n in RECORDED} | {n: (src, 1) for n, src in BORROWED.items()}
    for name, (source, half_steps) in keys.items():
        y = make_key(*read(folder / f"{source}.wav"), half_steps)
        assert np.abs(y).max() < 1, name
        with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((y * 32767).astype("<i2").tobytes())
    print(f"wrote {len(keys)} keys to {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
