"""The Save button, which does not save."""

import pytest
from PySide6.QtCore import Qt

from notcrypto import audio
from notcrypto.ui import games

from .helpers import make_window, stub_games


@pytest.fixture
def playing(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None] * 6)
    w = make_window(qtbot)
    g = w.page("gauntlet")
    assert not g.save_button.isVisible()
    w._start_gauntlet(tmp_path / "x.annoyed")
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=3000)
    return w, g


def test_save_says_no(qtbot, playing, monkeypatch):
    heard = []
    monkeypatch.setattr(audio, "play_sound", heard.append)
    _w, g = playing
    assert g.save_button.isVisible() and g.save_button.text() == "Save"
    qtbot.mouseClick(g.save_button, Qt.LeftButton)
    d = g.no_dialog
    assert d.isVisible() and d.answer.text() == "No."
    assert heard == ["press", "nope"]
    assert g.current_game.paused            # the safe's clock doesn't run behind it
    d.ok.click()
    assert not d.isVisible()
    assert not g.current_game.paused and g.running


def test_the_next_game_waits_behind_the_popup(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None] * 6)
    w = make_window(qtbot)
    g = w.page("gauntlet")
    w._start_gauntlet(tmp_path / "x.annoyed")
    g.save_button.click()                   # still in the lobby
    qtbot.wait(150)
    assert g.current_game is None
    g.no_dialog.reject()
    assert g.current_game is not None


def test_save_goes_away_when_the_run_is_over(playing, tmp_path):
    _w, g = playing
    g.force_finish(tmp_path / "x")
    assert not g.save_button.isVisible()


@pytest.mark.parametrize("size", [(1100, 800), (900, 680)])
def test_save_sits_beside_the_sound_button(qtbot, playing, size):
    w, g = playing
    w.resize(*size)
    qtbot.wait(5)
    save, mute = (b.rect().translated(b.mapTo(w, b.rect().topLeft()))
                  for b in (g.save_button, w.mute_button))
    assert not save.intersects(mute)
    assert save.top() == mute.top() and 0 < mute.left() - save.right() <= 12


@pytest.mark.parametrize("size", [(1100, 800), (900, 680)])
@pytest.mark.parametrize("game_id", sorted(games.GAME_WIDGETS))
def test_save_covers_nothing(qtbot, monkeypatch, tmp_path, game_id, size):
    from PySide6.QtWidgets import QAbstractButton, QLabel
    from notcrypto.ui.games.loteria import NeighborPanel, Tabla
    real = games.GAME_WIDGETS[game_id]
    for other in list(games.GAME_WIDGETS):
        monkeypatch.setitem(games.GAME_WIDGETS, other, real)
    w = make_window(qtbot)
    w.resize(*size)
    g = w.page("gauntlet")
    w._start_gauntlet(tmp_path / "x.annoyed")
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=3000)
    game = g.current_game
    if game_id == "piano":
        game._finish_boot()
    qtbot.wait(20)
    save = g.save_button.geometry()
    for kind in (QLabel, QAbstractButton, Tabla, NeighborPanel):
        for thing in game.findChildren(kind):
            if not thing.isVisible() or isinstance(thing, QLabel) and not thing.text().strip():
                continue
            box = thing.rect().translated(thing.mapTo(g, thing.rect().topLeft()))
            if isinstance(thing, QLabel) and not thing.wordWrap():
                box.setWidth(min(box.width(), thing.sizeHint().width()))
            elif isinstance(thing, QLabel):
                box = thing.fontMetrics().boundingRect(box, int(Qt.TextWordWrap), thing.text())
            assert not box.intersects(save), (thing, box, save)
