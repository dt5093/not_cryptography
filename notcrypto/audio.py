"""Best-effort beeps. If anything at all goes wrong, the piano just goes quiet."""

from __future__ import annotations

import os

SAMPLE_RATE = 44_100
_disabled = False


def _load_backend():
    import sounddevice  # noqa: PLC0415 - optional, may fail without PortAudio

    return sounddevice


def play_tone(freq: float, duration: float = 0.3) -> None:
    global _disabled
    if _disabled or os.environ.get("NOTCRYPTO_SILENT") == "1":
        return
    try:
        import numpy as np

        backend = _load_backend()
        t = np.arange(int(SAMPLE_RATE * duration)) / SAMPLE_RATE
        wave = 0.3 * np.sin(2 * np.pi * freq * t)
        fade = min(len(wave) // 4, int(SAMPLE_RATE * 0.02))
        if fade:
            ramp = np.linspace(0.0, 1.0, fade)
            wave[:fade] *= ramp
            wave[-fade:] *= ramp[::-1]
        backend.play(wave.astype(np.float32), SAMPLE_RATE)
    except Exception:
        _disabled = True
