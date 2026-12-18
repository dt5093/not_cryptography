import random

import pytest

from notcrypto import audio
from notcrypto.audio import Mixer
from notcrypto.ui.games import GAME_WIDGETS

from .helpers import get_to_home, make_window


@pytest.fixture(autouse=True)
def fresh_mixer(monkeypatch):
    monkeypatch.setattr(audio, "_mixer", Mixer())


EXPECTED = {
    "safecracker": ("games", 0.15),   # quiet, so the click still comes through
    "colorbynumber": ("games", 1.0),
    "piano": ("games", 0.0),          # paused: you need to hear the notes
    "pleasewait": ("lobby", 1.0),     # it's a hold queue, so: hold music
    "minesweeper": ("games", 1.0),
    "loteria": ("loteria", 1.0),
}


def test_every_game_has_its_music():
    assert set(EXPECTED) == set(GAME_WIDGETS)
    for game_id, (track, level) in EXPECTED.items():
        cls = GAME_WIDGETS[game_id]
        assert (cls.MUSIC, cls.MUSIC_LEVEL) == (track, level), game_id


@pytest.mark.parametrize("game_id", sorted(EXPECTED))
def test_showing_a_game_starts_its_music(qtbot, game_id):
    cls = GAME_WIDGETS[game_id]
    kw = {"rng": random.Random(1)} if "rng" in cls.__init__.__code__.co_varnames else {}
    w = cls(progress_label="Game 1/6", **kw)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    assert (audio.current_track(), audio.music_level()) == EXPECTED[game_id]


def test_menus_play_the_lobby_music(qtbot):
    audio.play_music("games")
    audio.set_music_level(0.0)
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    assert (audio.current_track(), audio.music_level()) == ("lobby", 1.0)


def test_leaving_a_game_goes_back_to_lobby_music(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    g = w.page("gauntlet")
    audio.play_music("loteria")
    g._drop_game()
    assert (audio.current_track(), audio.music_level()) == ("lobby", 1.0)


# The mute button ---------------------------------------------------------------

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402


def mute_button(w):
    return w.findChild(QPushButton, "mute")


def test_mute_button_sits_in_the_top_right_corner(qtbot):
    w = make_window(qtbot)
    b = mute_button(w)
    assert b.isVisible() and b.icon_name == "speaker"
    pos = b.mapTo(w, b.rect().topRight())
    assert pos.x() > w.width() - 60 and pos.y() < 60
    assert b.accessibleName() == "Mute sound"


def test_clicking_mute_silences_and_is_remembered(qtbot):
    w = make_window(qtbot)
    qtbot.mouseClick(mute_button(w), Qt.LeftButton)
    assert audio.is_muted() and mute_button(w).icon_name == "speaker-off"
    audio._mixer.muted = False                # a fresh run…
    w2 = make_window(qtbot)                   # …reads the saved setting
    assert audio.is_muted() and mute_button(w2).icon_name == "speaker-off"
    qtbot.mouseClick(mute_button(w2), Qt.LeftButton)
    assert not audio.is_muted() and mute_button(w2).icon_name == "speaker"


def test_m_key_toggles_mute(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    qtbot.keyClick(w, Qt.Key_M)
    assert audio.is_muted()
    qtbot.keyClick(w, Qt.Key_M)
    assert not audio.is_muted()


def test_mute_button_stays_on_top_of_every_page(qtbot):
    w = make_window(qtbot)
    for name in ("terms", "home", "lock", "unlock", "gauntlet"):
        w.show_page(name)
        b = mute_button(w)
        assert b.isVisible()
        top = w.childAt(b.mapTo(w, b.rect().center()))
        assert top is b, name


@pytest.mark.parametrize("game_id", sorted(EXPECTED))
def test_mute_button_never_covers_game_text(qtbot, game_id):
    import random as _r
    w = make_window(qtbot)
    w.resize(1100, 731)
    g = w.page("gauntlet")
    w.show_page("gauntlet")
    cls = GAME_WIDGETS[game_id]
    kw = {"rng": _r.Random(1)} if "rng" in cls.__init__.__code__.co_varnames else {}
    game = cls(progress_label="Game 6/6", **kw)
    g.inner.addWidget(game)
    g.inner.setCurrentWidget(game)
    qtbot.wait(10)
    b = mute_button(w)
    button = b.geometry().translated(b.parentWidget().mapTo(w, b.parentWidget().rect().topLeft()))
    for label in (game.header, game.instructions):
        fm = label.fontMetrics()
        text_rect = label.contentsRect()
        drawn = fm.boundingRect(text_rect, int(label.alignment()) | Qt.TextWordWrap, label.text())
        drawn.translate(label.mapTo(w, label.rect().topLeft()))
        assert not drawn.intersects(button), (game_id, label.objectName())
