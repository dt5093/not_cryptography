import numpy as np
import pytest

from notcrypto import audio, sounds
from notcrypto.audio import SAMPLE_RATE, Mixer

EXPECTED = {"press", "tick", "turn", "ready", "notice", "error", "locked", "unlocked", "win",
            "lose", "dig", "patch", "flag", "unflag", "boom", "paint", "erase", "grab", "ratchet",
            "slip", "flip", "bean", "nope", "shuffle"}


def test_every_sound_is_there():
    assert set(sounds.SOUNDS) == EXPECTED


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_a_sound_is_clean(name):
    s = sounds.render(name)
    assert s.dtype == np.float32 and np.isfinite(s).all()
    peak = np.abs(s).max()
    assert 0.02 < peak <= sounds.LOUDEST, peak          # you can hear it, and it can't blast
    assert abs(s[0]) < 0.02 and abs(s[-1]) < 0.005      # no pop at either end
    assert abs(s.mean()) < 0.01
    assert np.array_equal(s, sounds.render(name))       # the same every time


def test_sounds_you_hear_all_the_time_are_short_and_quiet():
    for name in ("press", "tick", "paint", "erase", "ratchet", "dig", "flag", "unflag", "bean"):
        s = sounds.render(name)
        assert len(s) <= 0.2 * SAMPLE_RATE, name
        assert np.abs(s).max() <= 0.2, name


def test_nothing_drags_on():
    for name in EXPECTED:
        assert len(sounds.render(name)) <= 2.0 * SAMPLE_RATE, name


@pytest.fixture
def mixer(monkeypatch):
    m = Mixer()
    monkeypatch.setattr(audio, "_mixer", m)
    monkeypatch.setattr(audio, "_ensure_stream", lambda: True)
    monkeypatch.setattr(audio, "_last_played", {})
    return m


def test_playing_a_sound_goes_through_the_mixer(mixer):
    audio.play_sound("press")
    assert len(mixer._effects) == 1


def test_a_fast_drag_does_not_pile_up_the_same_sound(mixer):
    for _ in range(50):
        audio.play_sound("paint")
    assert len(mixer._effects) == 1
    audio.play_sound("erase")            # a different one still plays
    assert len(mixer._effects) == 2
