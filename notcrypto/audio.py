"""NC101's sound: one mixer stream that plays looping music and sound effects together.

Best effort, always: if there's no sound device (or no PortAudio), everything just goes
quiet and nothing raises. With NOTCRYPTO_SILENT=1 (tests) no stream is ever opened, but
the mixer still keeps track of what would be playing.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import wave
from pathlib import Path
from time import monotonic, sleep

import numpy as np

from notcrypto import outputs, sounds

SAMPLE_RATE = 22_050
MUSIC_RMS = 0.07     # every track is scaled to about this loudness, under the effects
FADE_SECONDS = 0.25  # level changes and track switches fade over this long
EFFECT_GAIN = 0.3
WATCH_SECONDS = 1.0   # how often to check whether headphones came or went
REPEAT_SECONDS = 0.05  # the same effect never starts more often than this
VOICE_DUCK = 0.25    # the music dips to this much of its volume while the caller speaks
SHOUT = 55           # his "¡Lotería!"; clips 1-54 are the cards

TRACKS = {
    "lobby": "bossa-nova.wav",         # Bossa Nova by Joth (CC0): menus and Please Wait
    "games": "flowerbed-fields.wav",   # Flowerbed Fields by Zane Little Music (CC0)
    "loteria": "loteria.wav",          # NC101's own mariachi loop (scripts/make_music.py)
}


class Mixer:
    """Pure mixing logic. The sound card's callback calls render(); tests call it directly."""

    def __init__(self, sample_rate: int = SAMPLE_RATE) -> None:
        self.sr = sample_rate
        self.track: str | None = None
        self._music: np.ndarray | None = None
        self.position = 0
        self._gain = 0.0          # where the music's volume is now
        self.level = 1.0          # where it's heading
        self._old: list | None = None  # [samples, position, gain] of a track fading out
        self._effects: list[list] = []  # [samples, position]
        self._voice: list | None = None  # [samples, position]: one voice at a time
        self.muted = False
        self._lock = threading.Lock()

    def set_track(self, name: str, samples: np.ndarray) -> None:
        with self._lock:
            if name == self.track:
                return
            if self._music is not None:
                self._old = [self._music, self.position, self._gain]
            self.track, self._music, self.position, self._gain = name, samples, 0, 0.0

    def set_level(self, level: float) -> None:
        with self._lock:
            self.level = float(level)

    def add_effect(self, samples: np.ndarray) -> None:
        with self._lock:
            self._effects.append([samples, 0])

    def say(self, samples: np.ndarray) -> None:
        """Play a voice over the music. A new call cuts off the last one with a tiny fade."""
        with self._lock:
            if self._voice is not None:
                old, pos = self._voice
                tail = old[pos:pos + self.sr // 50].copy()
                self._effects.append([tail * np.linspace(1, 0, len(tail), dtype=np.float32), 0])
            self._voice = [samples, 0]

    def _step(self, start: float, target: float, n: int) -> tuple[np.ndarray, float]:
        """Per-sample gains moving from start toward target at one full swing per fade."""
        rate = 1.0 / (FADE_SECONDS * self.sr)
        moved = np.minimum(np.arange(1, n + 1) * rate, abs(target - start))
        gains = (start + np.sign(target - start) * moved).astype(np.float32)
        return gains, float(gains[-1]) if n else start

    @staticmethod
    def _loop(samples: np.ndarray, pos: int, n: int) -> tuple[np.ndarray, int]:
        idx = (pos + np.arange(n)) % len(samples)
        return samples[idx], (pos + n) % len(samples)

    def render(self, n: int) -> np.ndarray:
        out = np.zeros(n, dtype=np.float32)
        with self._lock:
            if self._music is not None:
                seg, self.position = self._loop(self._music, self.position, n)
                level = self.level * (VOICE_DUCK if self._voice is not None else 1.0)
                gains, self._gain = self._step(self._gain, level, n)
                out += seg * gains
            if self._old is not None:
                samples, pos, gain = self._old
                seg, pos = self._loop(samples, pos, n)
                gains, gain = self._step(gain, 0.0, n)
                out += seg * gains
                self._old = None if gain <= 0 else [samples, pos, gain]
            if self._voice is not None:
                samples, pos = self._voice
                chunk = samples[pos:pos + n]
                out[:len(chunk)] += chunk
                self._voice = [samples, pos + n] if pos + n < len(samples) else None
            still = []
            for eff in self._effects:
                samples, pos = eff
                chunk = samples[pos:pos + n]
                out[:len(chunk)] += chunk
                eff[1] = pos + len(chunk)
                if eff[1] < len(samples):
                    still.append(eff)
            self._effects = still
            if self.muted:
                out[:] = 0
        return np.clip(out, -1.0, 1.0)


_mixer = Mixer()
_stream = None
_disabled = False
_opened_on: int | None = None   # the output device the stream was opened for
_watching = False
_retry_at = 0.0
_failures = 0
_cache: dict[str, np.ndarray] = {}
_last_played: dict[str, float] = {}


def _load_backend():
    import sounddevice  # noqa: PLC0415 - optional, may fail without PortAudio

    return sounddevice


def _silent() -> bool:
    return _disabled or os.environ.get("NOTCRYPTO_SILENT") == "1"


def _open_stream(look_again: bool = False):
    """Start playing on the computer's current output. The sound library only looks for devices
    once, so after one comes or goes it has to be told to look again."""
    backend = _load_backend()
    if look_again:
        backend._terminate()
        backend._initialize()

    def callback(outdata, frames, _time, _status):
        outdata[:, 0] = _mixer.render(frames)

    stream = backend.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                                  callback=callback)
    stream.start()
    return stream


def _ensure_stream() -> bool:
    """Open the one output stream the first time anything plays."""
    global _stream, _disabled, _opened_on
    if _silent():
        return False
    if _stream is not None:
        return True
    if _watching:
        return False     # it's moving to another output right now
    try:
        _opened_on = outputs.default_output()
        _stream = _open_stream()
    except Exception:
        _disabled = True
        _stream = None
        return False
    _start_watching()
    return True


# Following the output: headphones connect, and the sound moves to them -----------------

def _start_watching() -> None:
    global _watching
    _watching = True
    threading.Thread(target=_watch, name="nc101-output", daemon=True).start()


def _watch() -> None:
    while True:
        sleep(WATCH_SECONDS)
        try:
            _check_output(monotonic())
        except Exception:
            pass    # sound is best effort; look again next time


def _check_output(now: float) -> None:
    """Move to the computer's current output if that has changed or ours has stopped. Runs off
    the main thread, because Bluetooth can take a moment to open."""
    global _stream, _opened_on, _retry_at, _failures
    device = outputs.default_output()
    if device == 0:
        return      # nothing to play on; wait for something
    moved = device is not None and device != _opened_on
    stopped = _stream is None or not _stream.active
    if not moved and not stopped:
        return
    if now < _retry_at:
        return
    old, _stream = _stream, None
    if old is not None:
        try:
            old.abort()
        except Exception:
            pass    # its device may already be gone
        old.close()
    try:
        _stream = _open_stream(look_again=True)
        _opened_on, _failures, _retry_at = device, 0, 0.0
    except Exception:
        _failures += 1
        _retry_at = now + min(30, 2 ** _failures)


def _assets() -> Path:
    """The assets folder, from the source tree or from inside a packaged build."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "assets"


def music_dir() -> Path:
    return _assets() / "music"


def piano_dir() -> Path:
    return _assets() / "piano"


def voice_dir() -> Path:
    return _assets() / "loteria" / "calls"


def _read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return raw.astype(np.float32) / 32768


def load_track(name: str) -> np.ndarray:
    if name not in _cache:
        samples = _read_wav(music_dir() / TRACKS[name])
        rms = float(np.sqrt(np.mean(samples ** 2))) or 1.0
        _cache[name] = samples * (MUSIC_RMS / rms)
    return _cache[name]


def load_note(note: str) -> np.ndarray:
    """A real Steinway playing this note, e.g. "C#4" (made by scripts/make_piano.py)."""
    key = f"piano {note}"
    if key not in _cache:
        _cache[key] = _read_wav(piano_dir() / f"{note.replace('#', 's')}.wav")
    return _cache[key]


def load_call(number: int) -> np.ndarray:
    """The Lotería caller saying card `number` (or SHOUT)."""
    key = f"call {number}"
    if key not in _cache:
        _cache[key] = _read_wav(voice_dir() / f"{number:02d}.wav")
    return _cache[key]


# What the rest of the app calls -------------------------------------------------

def play_tone(freq: float, duration: float = 0.3, volume: float = 1.0) -> None:
    t = np.arange(int(SAMPLE_RATE * duration)) / SAMPLE_RATE
    wave_ = (EFFECT_GAIN * volume * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    fade = min(len(wave_) // 4, int(SAMPLE_RATE * 0.02))
    if fade:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        wave_[:fade] *= ramp
        wave_[-fade:] *= ramp[::-1]
    if _ensure_stream():
        _mixer.add_effect(wave_)


def play_sound(name: str) -> None:
    """One of the effects in notcrypto.sounds, like "press" or "boom"."""
    now = monotonic()
    if now - _last_played.get(name, -1.0) < REPEAT_SECONDS:
        return
    _last_played[name] = now
    key = f"sound {name}"
    if key not in _cache:
        _cache[key] = sounds.render(name)
    if _ensure_stream():
        _mixer.add_effect(_cache[key])


def play_note(note: str) -> None:
    """One piano key. Notes ring over each other, like on a real piano."""
    try:
        samples = load_note(note)
    except (OSError, wave.Error, EOFError):
        from notcrypto.games.piano import note_freq  # noqa: PLC0415

        play_tone(note_freq(note))
        return
    if _ensure_stream():
        _mixer.add_effect(samples)


def call_card(number: int) -> None:
    """The caller announces a card (or SHOUT), with the music dipping under him."""
    try:
        samples = load_call(number)
    except (OSError, wave.Error, EOFError):
        return  # the card's name is on screen anyway
    if _ensure_stream():
        _mixer.say(samples)


def play_music(name: str) -> None:
    try:
        _mixer.set_track(name, load_track(name))
    except (OSError, KeyError, wave.Error):
        return
    _ensure_stream()


def set_music_level(level: float) -> None:
    _mixer.set_level(level)


def current_track() -> str | None:
    return _mixer.track


def music_level() -> float:
    return _mixer.level


# Mute, remembered in the same config.json as the master key -------------------------

def _config_file() -> Path:
    from notcrypto.masterkey import config_dir  # noqa: PLC0415

    return config_dir() / "config.json"


def _read_config() -> dict:
    try:
        data = json.loads(_config_file().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def is_muted() -> bool:
    return _mixer.muted


def restore_mute() -> None:
    _mixer.muted = bool(_read_config().get("muted", False))


def set_muted(muted: bool) -> None:
    _mixer.muted = muted
    config = _read_config()
    config["muted"] = muted
    try:
        path = _config_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config))
    except OSError:
        pass
