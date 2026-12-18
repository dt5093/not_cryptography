"""Alex, the Lotería caller: one clip per card, music dipping under him, never a crash."""

import numpy as np
import pytest

from notcrypto import audio
from notcrypto.audio import SAMPLE_RATE, VOICE_DUCK, Mixer
from notcrypto.games.loteria import CARDS


@pytest.fixture
def mixer(monkeypatch):
    m = Mixer()
    monkeypatch.setattr(audio, "_mixer", m)
    return m


def loud(seconds=4.0):
    return np.full(int(SAMPLE_RATE * seconds), 0.5, dtype=np.float32)


def test_there_is_a_clear_short_clip_for_every_card_and_the_shout():
    for n in [c.number for c in CARDS] + [audio.SHOUT]:
        clip = audio.load_call(n)
        assert 0.4 * SAMPLE_RATE < len(clip) < 2.0 * SAMPLE_RATE, n
        assert 0.1 < float(np.abs(clip).max()) <= 1.0, n


def test_music_dips_under_the_voice_and_comes_back(mixer):
    mixer.set_track("x", loud())
    for _ in range(40):
        mixer.render(512)
    assert mixer.render(512)[-1] == pytest.approx(0.5, abs=0.01)
    mixer.say(np.zeros(SAMPLE_RATE, dtype=np.float32))     # a silent "voice": only the dip shows
    for _ in range(20):
        under = mixer.render(512)
    assert under[-1] == pytest.approx(0.5 * VOICE_DUCK, abs=0.01)
    for _ in range(50):
        after = mixer.render(512)
    assert after[-1] == pytest.approx(0.5, abs=0.01)


def test_a_new_call_replaces_the_old_one_instead_of_talking_over_it(mixer):
    mixer.say(loud())
    mixer.render(512)
    mixer.say(np.zeros(SAMPLE_RATE, dtype=np.float32))
    for _ in range(4):
        out = mixer.render(512)
    assert abs(out[-1]) < 0.01


def test_mute_silences_him(mixer):
    mixer.muted = True
    mixer.say(loud())
    assert not mixer.render(512).any()


def test_a_missing_clip_is_just_quiet(mixer, monkeypatch, tmp_path):
    monkeypatch.setattr(audio, "voice_dir", lambda: tmp_path)
    monkeypatch.setattr(audio, "_cache", {})
    audio.call_card(1)
    audio.call_card(999)
