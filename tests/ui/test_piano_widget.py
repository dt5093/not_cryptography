from PySide6.QtCore import Qt

from notcrypto.games.piano import KEYMAP, Melody
from notcrypto.ui.games import GAME_WIDGETS
from notcrypto.ui.games.piano import PianoWidget

TINY = Melody("t", ["C4", "E4", "G4"], "a tiny hint")


def make(qtbot, size=(1100, 800), **kw):
    kw.setdefault("melody", TINY)
    kw.setdefault("boot_seconds", 0)
    w = PianoWidget(progress_label="Game 1/6", **kw)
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


def _mercy(w):
    from PySide6.QtWidgets import QPushButton
    return w.findChild(QPushButton, "piano-mercy")


def _sheet(w):
    from PySide6.QtWidgets import QLabel
    return w.findChild(QLabel, "piano-sheet")


def test_mercy_sheet_lists_every_melody(qtbot):
    from notcrypto.games.piano import MELODIES, key_letters
    w = make(qtbot)
    assert not _sheet(w).isVisible()
    qtbot.mouseClick(_mercy(w), Qt.LeftButton)
    assert _sheet(w).isVisible() and w.hint.isVisible()      # you need both at once
    assert w.keys.height() >= 160
    text = _sheet(w).text()
    for m in MELODIES:
        assert m.name in text and key_letters(m.notes) in text
    qtbot.mouseClick(_mercy(w), Qt.LeftButton)
    assert not _sheet(w).isVisible()


def test_the_mercy_sheet_and_the_keys_both_fit_the_smallest_window(qtbot):
    w = make(qtbot, size=(900, 680))
    w.toggle_mercy()
    qtbot.wait(10)
    sheet = _sheet(w)
    assert sheet.width() >= sheet.sizeHint().width() and sheet.height() >= sheet.sizeHint().height()
    assert w.keys.height() >= 160 and not sheet.geometry().intersects(w.keys.geometry())


def test_boot_lines_give_way_to_the_hint(qtbot):
    w = make(qtbot, boot_seconds=10)
    assert w.boot.isVisible() and not w.hint.isVisible()
    w._finish_boot()
    assert w.hint.isVisible() and not w.boot.isVisible()


def test_progress_shows_one_segment_per_note(qtbot):
    w = make(qtbot)
    assert (w.segments.count, w.segments.filled) == (3, 0)
    qtbot.keyClicks(w, "ad")
    assert w.segments.filled == 2


def test_typing_still_plays_after_opening_the_sheet(qtbot):
    from notcrypto.games.piano import MELODIES, key_letters
    melody = MELODIES[1]
    w = make(qtbot, melody=melody)
    assert _mercy(w).focusPolicy() == Qt.NoFocus
    qtbot.mouseClick(_mercy(w), Qt.LeftButton)
    with qtbot.waitSignal(w.finished, timeout=1000) as sig:
        qtbot.keyClicks(w, key_letters(melody.notes).replace(" ", "").lower())
    assert sig.args == [True]
