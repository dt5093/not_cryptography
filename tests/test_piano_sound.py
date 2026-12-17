"""The piano game plays recordings of a real piano, one file per key."""

import numpy as np
import pytest

from notcrypto import audio
from notcrypto.audio import SAMPLE_RATE, Mixer
from notcrypto.games.piano import KEYMAP, note_freq

NOTES = list(KEYMAP.values())


def cents_off(samples, expected):
    """How far the strongest partial near the expected pitch is from it, in cents."""
    part = samples[int(0.1 * SAMPLE_RATE):int(1.6 * SAMPLE_RATE)]
    n = 1 << 18
    spectrum = np.abs(np.fft.rfft(part * np.hanning(len(part)), n))
    freqs = np.fft.rfftfreq(n, 1 / SAMPLE_RATE)
    near = (freqs > expected * 0.9) & (freqs < expected * 1.1)
    peak = freqs[near][spectrum[near].argmax()]
    return 1200 * np.log2(peak / expected)


@pytest.mark.parametrize("note", NOTES)
def test_every_key_has_a_recording_in_tune(note):
    samples = audio.load_note(note)
    assert samples.dtype == np.float32
    assert abs(cents_off(samples, note_freq(note))) < 15


@pytest.mark.parametrize("note", NOTES)
def test_notes_sound_at_once_ring_and_die_away(note):
    s = np.abs(audio.load_note(note))
    first = np.nonzero(s > 0.1 * s.max())[0][0]
    assert first < 0.03 * SAMPLE_RATE                 # no lag after pressing a key
    assert len(s) > 2 * SAMPLE_RATE
    assert s[-20:].max() < 0.002                      # no click at the end
    assert s.max() < 0.6


def test_keys_are_about_as_loud_as_each_other():
    half = SAMPLE_RATE // 2
    loud = [float(np.sqrt(np.mean(audio.load_note(n)[:half] ** 2))) for n in NOTES]
    assert max(loud) < 1.3 * min(loud)


def test_it_is_a_piano_not_a_beep():
    """A real string has overtones; the old beep was a single sine wave."""
    s = audio.load_note("C4")[:SAMPLE_RATE]
    spectrum = np.abs(np.fft.rfft(s * np.hanning(len(s))))     # 1 Hz per bin
    f = note_freq("C4")
    level = [spectrum[int(f * k) - 8:int(f * k) + 9].max() for k in (1, 2, 3)]
    assert level[1] > 0.02 * level[0] and level[2] > 0.02 * level[0]


def playing(monkeypatch):
    m = Mixer()
    monkeypatch.setattr(audio, "_mixer", m)
    monkeypatch.setattr(audio, "_ensure_stream", lambda: True)
    return m


def test_play_note_plays_the_recording_and_notes_overlap(monkeypatch):
    m = playing(monkeypatch)
    audio.play_note("C4")
    audio.play_note("E4")
    assert len(m._effects) == 2
    assert m._effects[0][0] is audio.load_note("C4")


def test_a_missing_recording_falls_back_to_a_beep(monkeypatch, tmp_path):
    m = playing(monkeypatch)
    monkeypatch.setattr(audio, "piano_dir", lambda: tmp_path)
    monkeypatch.setattr(audio, "_cache", {})
    audio.play_note("C4")
    assert len(m._effects) == 1


def test_the_piano_game_plays_the_key_you_press(qtbot, monkeypatch):
    from notcrypto.ui.games import GAME_WIDGETS
    played = []
    monkeypatch.setattr(audio, "play_note", played.append)
    w = GAME_WIDGETS["piano"](boot_seconds=0)
    qtbot.addWidget(w)
    qtbot.waitUntil(lambda: w.booted)
    w.play("u")
    assert played == ["A#4"]
