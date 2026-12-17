import numpy as np
import pytest

from notcrypto import audio
from notcrypto.audio import SAMPLE_RATE, Mixer


def tone(n=SAMPLE_RATE // 10, value=0.5):
    return np.full(n, value, dtype=np.float32)


def settle(m, seconds=1.0):
    return m.render(int(SAMPLE_RATE * seconds))


# The mixer ---------------------------------------------------------------------

def test_silence_when_nothing_plays():
    assert not settle(Mixer()).any()


def test_music_loops_forever():
    m = Mixer()
    m.set_track("a", tone(1000, 0.2))
    settle(m)
    out = m.render(5000)   # five times the track length, still going
    assert np.allclose(out, 0.2, atol=1e-6)


def test_an_effect_plays_over_the_music_instead_of_cutting_it():
    m = Mixer()
    m.set_track("a", tone(1000, 0.2))
    settle(m)
    m.add_effect(tone(100, 0.3))
    out = m.render(200)
    assert np.allclose(out[:100], 0.5, atol=1e-6)    # music + effect together
    assert np.allclose(out[100:], 0.2, atol=1e-6)    # effect done, music carries on


def test_effects_overlap():
    m = Mixer()
    m.add_effect(tone(100, 0.25))
    m.add_effect(tone(100, 0.25))
    assert np.allclose(m.render(100), 0.5)


def test_level_changes_fade_without_jumps():
    m = Mixer()
    m.set_track("a", tone(1000, 0.4))
    settle(m)
    m.set_level(0.0)
    out = m.render(SAMPLE_RATE)
    assert np.max(np.abs(np.diff(out))) < 0.01      # no click
    assert abs(out[-1]) < 1e-6                       # and it gets there


def test_same_track_again_keeps_its_place():
    m = Mixer()
    ramp = np.linspace(0, 0.5, 1000).astype(np.float32)
    m.set_track("a", ramp)
    settle(m, 0.01)
    pos = m.position
    m.set_track("a", ramp)
    assert m.position == pos


def test_switching_tracks_crossfades():
    m = Mixer()
    m.set_track("a", tone(1000, 0.4))
    settle(m)
    m.set_track("b", tone(1000, -0.4))
    out = m.render(SAMPLE_RATE)
    assert np.max(np.abs(np.diff(out))) < 0.01
    assert np.isclose(out[-1], -0.4, atol=1e-6)
    assert m.track == "b"


def test_muted_is_silent_but_time_moves_on():
    m = Mixer()
    m.set_track("a", np.linspace(0, 0.5, 1000).astype(np.float32))
    settle(m, 0.01)
    m.muted = True
    m.add_effect(tone(100, 0.5))
    before = m.position
    assert not m.render(300).any()
    assert m.position == (before + 300) % 1000


def test_output_never_clips():
    m = Mixer()
    for _ in range(5):
        m.add_effect(tone(100, 0.9))
    out = m.render(100)
    assert out.max() <= 1.0 and out.min() >= -1.0


# The tracks --------------------------------------------------------------------

def test_three_tracks_ship_and_load():
    assert set(audio.TRACKS) == {"lobby", "games", "loteria"}
    for name in audio.TRACKS:
        samples = audio.load_track(name)
        assert samples.dtype == np.float32
        assert len(samples) > SAMPLE_RATE * 10, name
        rms = float(np.sqrt(np.mean(samples ** 2)))
        assert abs(rms - audio.MUSIC_RMS) < 0.01, (name, rms)   # all about as loud


def test_mariachi_loop_is_rendered_from_the_script():
    from scripts.make_music import BARS, EIGHTH, render
    samples = render()
    assert len(samples) == int(BARS * 6 * EIGHTH * SAMPLE_RATE)
    assert np.abs(samples).max() <= 0.86


# The module (silent in tests, but it still keeps track) -------------------------------

def test_play_music_and_level_are_remembered_even_when_silent(monkeypatch):
    monkeypatch.setattr(audio, "_mixer", Mixer())
    audio.play_music("games")
    audio.set_music_level(0.15)
    assert audio.current_track() == "games"
    assert audio.music_level() == 0.15


def test_mute_is_saved_between_runs(monkeypatch):
    monkeypatch.setattr(audio, "_mixer", Mixer())
    assert audio.is_muted() is False
    audio.set_muted(True)
    monkeypatch.setattr(audio, "_mixer", Mixer())   # a fresh start reads it back
    audio.restore_mute()
    assert audio.is_muted() is True


def test_mute_keeps_the_master_key(monkeypatch):
    from notcrypto import masterkey
    masterkey.set_master_key("correct horse battery")
    audio.set_muted(True)
    assert masterkey.load_fingerprint() is not None


@pytest.mark.parametrize("error", [ImportError("no portaudio"), RuntimeError("no device")])
def test_no_sound_device_means_quiet_not_crashes(monkeypatch, error):
    monkeypatch.setenv("NOTCRYPTO_SILENT", "0")
    monkeypatch.setattr(audio, "_disabled", False)
    monkeypatch.setattr(audio, "_stream", None)

    class Broken:
        def OutputStream(self, *a, **k):
            raise error

    def backend():
        if isinstance(error, ImportError):
            raise error
        return Broken()

    monkeypatch.setattr(audio, "_load_backend", backend)
    audio.play_tone(440)
    audio.play_music("lobby")
    assert audio._disabled


def test_quieter_tones_really_are_quieter(monkeypatch):
    m = Mixer()
    monkeypatch.setattr(audio, "_mixer", m)
    monkeypatch.setattr(audio, "_ensure_stream", lambda: True)
    audio.play_tone(1100, 0.02, volume=0.25)
    audio.play_tone(1100, 0.02)
    quiet, loud = (np.abs(e[0]).max() for e in m._effects)
    assert np.isclose(quiet, loud * 0.25, rtol=0.01)
