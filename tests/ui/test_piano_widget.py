from PySide6.QtCore import Qt

from notcrypto.games.piano import KEYMAP, Melody
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.piano import PianoWidget

TINY = Melody("t", ["C4", "E4", "G4"], "a tiny hint")


def make(qtbot, size=(1100, 800), **kw):
    kw.setdefault("melody", TINY)
    kw.setdefault("boot_seconds", 0)
    w = PianoWidget(progress_label="Game 1/5", **kw)
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    qtbot.waitUntil(lambda: w.booted or kw["boot_seconds"] > 0, timeout=1000)
    return w


def test_registered():
    assert GAME_WIDGETS["piano"] is PianoWidget


def test_typing_the_melody_wins(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.keyClicks(w, "adg")
    assert sig.args == [True]


def test_clicking_keys_wins(qtbot):
    w = make(qtbot)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        for letter in "adg":
            qtbot.mouseClick(w.keys, Qt.LeftButton, pos=w.keys.key_rect(letter).center())
    assert sig.args == [True]


def test_wrong_note_resets(qtbot):
    w = make(qtbot)
    qtbot.keyClicks(w, "as")
    assert w.model.progress == 0
    assert "a tiny hint" in w.hint.text()


def test_keys_ignored_during_boot(qtbot):
    w = make(qtbot, boot_seconds=10)
    results = []
    w.finished.connect(results.append)
    qtbot.keyClicks(w, "adg")
    assert results == [] and not w.booted


def test_black_key_wins_overlap(qtbot):
    w = make(qtbot)
    assert w.keys.letter_at(w.keys.key_rect("w").center()) == "w"
    assert w.keys.letter_at(w.keys.key_rect("a").center()) == "a"


def test_all_keys_visible_at_minimum_size(qtbot):
    w = make(qtbot, size=(900, 680))
    for letter in KEYMAP:
        assert w.keys.rect().contains(w.keys.key_rect(letter)), letter
