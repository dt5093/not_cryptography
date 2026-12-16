import asyncio

import pytest

from conftest import GameHarness
from notcrypto import audio
from notcrypto.games.piano import KEYMAP, MELODIES, Melody, PianoModel, PianoScreen, note_freq

TINY = Melody("tiny", ["C4", "E4", "G4"], "hint")
KEY_FOR = {v: k for k, v in KEYMAP.items()}


def test_correct_sequence_done():
    m = PianoModel(TINY)
    assert m.press("C4") == "ok"
    assert m.press("E4") == "ok"
    assert m.press("G4") == "done"


def test_wrong_note_resets():
    m = PianoModel(TINY)
    m.press("C4")
    m.press("E4")
    assert m.press("F4") == "wrong"
    assert m.progress == 0
    assert m.press("E4") == "wrong"  # must start from the top


def test_note_freq():
    assert note_freq("A4") == pytest.approx(440.0)
    assert note_freq("C5") == pytest.approx(523.25, abs=0.01)
    assert note_freq("C#4") == pytest.approx(277.18, abs=0.01)


def test_all_melody_notes_playable():
    assert len(MELODIES) >= 5
    for mel in MELODIES:
        for n in mel.notes:
            assert n in KEYMAP.values(), (mel.name, n)
        assert mel.hint and mel.name.lower() not in mel.hint.lower()


def test_play_tone_never_raises_on_import_error(monkeypatch):
    monkeypatch.setenv("NOTCRYPTO_SILENT", "0")
    monkeypatch.setattr(audio, "_disabled", False)

    def boom():
        raise ImportError("no portaudio")

    monkeypatch.setattr(audio, "_load_backend", boom)
    audio.play_tone(440)
    assert audio._disabled


def test_play_tone_never_raises_on_device_error(monkeypatch):
    monkeypatch.setenv("NOTCRYPTO_SILENT", "0")
    monkeypatch.setattr(audio, "_disabled", False)

    class Broken:
        def play(self, *a, **k):
            raise RuntimeError("no device")

    monkeypatch.setattr(audio, "_load_backend", lambda: Broken())
    audio.play_tone(440)
    audio.play_tone(440)
    assert audio._disabled


class FastPiano(PianoScreen):
    BOOT_SECONDS = 0


async def test_playing_melody_wins():
    app = GameHarness(lambda: FastPiano(melody=TINY))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.pause()
        for n in TINY.notes:
            await pilot.press(KEY_FOR[n])
        await pilot.pause()
    assert app.result is True


async def test_keys_ignored_during_boot():
    class SlowBoot(PianoScreen):
        BOOT_SECONDS = 5

    app = GameHarness(lambda: SlowBoot(melody=TINY))
    async with app.run_test(size=(100, 45)) as pilot:
        await pilot.pause()
        for n in TINY.notes:
            await pilot.press(KEY_FOR[n])
        await pilot.pause()
        assert app.result is None
