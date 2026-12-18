"""Sound follows the computer's output: headphones that connect mid-game get the sound."""

import sys

import pytest

from notcrypto import audio, outputs
from notcrypto.audio import Mixer


class FakeStream:
    def __init__(self, backend):
        self.backend, self.active, self.closed = backend, False, False

    def start(self):
        self.active = True

    def abort(self):
        self.active = False

    def close(self):
        self.closed = True


class FakeBackend:
    def __init__(self):
        self.opened, self.log, self.broken = [], [], False

    def OutputStream(self, **kw):
        if self.broken:
            raise RuntimeError("not ready yet")
        self.opened.append(FakeStream(self))
        self.log.append("open")
        return self.opened[-1]

    def _terminate(self):
        assert all(s.closed for s in self.opened), "closed the library under a live stream"
        self.log.append("forget devices")

    def _initialize(self):
        self.log.append("look for devices")


@pytest.fixture
def sound(monkeypatch):
    """A pretend sound system, playing through the built-in speakers (device 1)."""
    backend = FakeBackend()
    backend.device = 1
    monkeypatch.setenv("NOTCRYPTO_SILENT", "0")
    monkeypatch.setattr(audio, "_mixer", Mixer())
    for name, value in dict(_stream=None, _disabled=False, _opened_on=None, _watching=False,
                            _retry_at=0.0, _failures=0, _last_played={}).items():
        monkeypatch.setattr(audio, name, value)
    monkeypatch.setattr(audio, "_load_backend", lambda: backend)
    monkeypatch.setattr(audio, "_start_watching", lambda: monkeypatch.setattr(audio, "_watching", True))
    monkeypatch.setattr(outputs, "default_output", lambda: backend.device)
    audio.play_sound("press")
    assert len(backend.opened) == 1
    return backend


def test_nothing_happens_while_the_output_stays_put(sound):
    for now in range(5):
        audio._check_output(now)
    assert len(sound.opened) == 1


def test_headphones_connecting_moves_the_sound(sound):
    sound.device = 2
    audio._check_output(1)
    old, new = sound.opened
    assert old.closed and new.active
    assert sound.log == ["open", "forget devices", "look for devices", "open"]
    audio._check_output(2)
    assert len(sound.opened) == 2            # once is enough


def test_the_music_keeps_its_place(sound):
    audio.play_music("lobby")
    audio._mixer.render(5000)
    before = audio._mixer.position
    sound.device = 2
    audio._check_output(1)
    assert audio._mixer.position == before and audio.current_track() == "lobby"


def test_a_stream_that_died_is_reopened(sound):
    sound.opened[0].active = False
    audio._check_output(1)
    assert len(sound.opened) == 2


def test_headphones_that_are_not_ready_are_tried_again_later(sound):
    sound.device, sound.broken = 2, True
    audio._check_output(1)
    audio.play_sound("boom")                 # meanwhile, quiet, not a crash
    assert audio._mixer._effects == [] or len(sound.opened) == 1
    sound.broken = False
    audio._check_output(1.1)                 # too soon
    assert len(sound.opened) == 1
    audio._check_output(60)
    assert len(sound.opened) == 2 and sound.opened[1].active


def test_no_output_at_all_waits_for_one(sound):
    sound.device = 0
    audio._check_output(1)
    assert len(sound.opened) == 1
    sound.device = 3
    audio._check_output(2)
    assert len(sound.opened) == 2


@pytest.mark.skipif(sys.platform != "darwin", reason="asks macOS")
def test_asking_macos_gives_a_device_number_or_nothing():
    device = outputs.default_output()
    assert device is None or isinstance(device, int)


@pytest.mark.skipif(sys.platform == "darwin", reason="other systems")
def test_other_systems_say_they_do_not_know():
    assert outputs.default_output() is None
