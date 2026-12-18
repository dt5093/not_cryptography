"""The Vault door look: our own fonts, readable text that always fits, no emoji, smooth changes."""

import random
import re

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFontInfo, QFontMetrics
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel

from notcrypto.ui import motion, theme
from notcrypto.ui.games import GAME_WIDGETS

from .helpers import make_window

PAGES = ["terms", "quiz", "download", "home", "lock", "unlock", "gauntlet", "arcade"]
SIZES = [(1100, 800), (900, 680), (1500, 950)]
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u23E9-\u23FF\uFE0F]")


@pytest.fixture(autouse=True)
def themed(qapp):
    theme.apply_theme(qapp)


def game_in_window(w, game_id):
    cls = GAME_WIDGETS[game_id]
    kw = {"rng": random.Random(1)} if "rng" in cls.__init__.__code__.co_varnames else {}
    if game_id == "piano":
        kw["boot_seconds"] = 0
    game = cls(progress_label="Game 6/6", **kw)
    g = w.page("gauntlet")
    g.inner.addWidget(game)
    g.inner.setCurrentWidget(game)
    w.show_page("gauntlet")
    return game


def check_text_fits(root, where):
    """Every visible label and button is inside its window and tall and wide enough."""
    for lab in root.findChildren(QLabel):
        if not lab.isVisible() or not lab.text().strip():
            continue
        rect = QRect(lab.mapTo(root, lab.rect().topLeft()), lab.size())
        name = f"{where}: {lab.objectName() or lab.text()[:30]!r}"
        assert root.rect().contains(rect), f"{name} is outside the window: {rect}"
        need = lab.heightForWidth(lab.width()) if lab.wordWrap() else lab.sizeHint().height()
        assert lab.height() >= need, f"{name} is cut off ({lab.height()} < {need})"
        if not lab.wordWrap():
            assert lab.width() >= lab.sizeHint().width(), f"{name} is too narrow"
        else:
            longest = max(lab.fontMetrics().horizontalAdvance(t) for t in lab.text().split())
            assert lab.contentsRect().width() >= longest, f"{name} breaks a word"
        parent = lab.parentWidget()
        assert parent.rect().contains(lab.geometry()), f"{name} spills out of its panel"
    for b in root.findChildren(QAbstractButton):
        if b.isVisible():
            rect = QRect(b.mapTo(root, b.rect().topLeft()), b.size())
            assert root.rect().contains(rect), f"{where}: button {b.text()!r} is outside"
            assert b.width() >= QFontMetrics(b.font()).horizontalAdvance(b.text()), b.text()


def test_our_fonts_load_and_are_the_ones_drawn(qapp):
    for font, family in ((theme.display_font(40), "Archivo"),
                         (theme.text_font(17), "Instrument Sans"),
                         (theme.mono_font(13), "Martian Mono")):
        assert QFontInfo(font).family() == family
    assert QFontInfo(qapp.font()).family() == "Instrument Sans"


def test_the_display_font_really_gets_wider_and_narrower():
    wide = QFontMetrics(theme.display_font(40, width=118)).horizontalAdvance("Lotería")
    narrow = QFontMetrics(theme.display_font(40, width=75)).horizontalAdvance("Lotería")
    assert wide > narrow * 1.2


def _luminance(hex_color):
    c = QColor(hex_color)
    parts = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
             for v in (c.redF(), c.greenF(), c.blueF())]
    return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]


@pytest.mark.parametrize("front,back", [("text", "bg"), ("secondary", "bg"), ("secondary", "raised"),
                                        ("butter", "raised"), ("red", "raised"), ("ink", "pink"),
                                        ("ink", "butter")])
def test_text_colors_are_easy_to_read(front, back):
    a, b = sorted((_luminance(theme.COLORS[front]), _luminance(theme.COLORS[back])), reverse=True)
    assert (a + .05) / (b + .05) >= 4.5


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_page_text_fits(qtbot, name, size):
    w = make_window(qtbot)
    w.resize(*size)
    w.show_page(name)
    qtbot.wait(5)
    check_text_fits(w, f"{name} {size}")


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("game_id", sorted(GAME_WIDGETS))
def test_game_text_fits(qtbot, game_id, size):
    w = make_window(qtbot)
    w.resize(*size)
    game_in_window(w, game_id)
    qtbot.wait(5)
    check_text_fits(w, f"{game_id} {size}")


@pytest.mark.parametrize("size", SIZES)
def test_the_longest_messages_fit(qtbot, size):
    from pathlib import Path
    from notcrypto.enigma import random_settings
    long = Path("/Users/someone/" + "a-rather-long-folder-name/" * 4 + "x" * 120 + ".txt.annoyed")
    w = make_window(qtbot)
    w.resize(*size)
    lock = w.page("lock")
    lock._done((long, random_settings(random.Random(1))))
    w.show_page("lock")
    qtbot.wait(5)
    check_text_fits(w, f"locked {size}")
    g = w.page("gauntlet")
    g.force_finish(long)
    w.show_page("gauntlet")
    g.notice("Finish unlocking a-file-with-quite-a-long-name.annoyed first")
    qtbot.wait(5)
    check_text_fits(w, f"finished {size}")


def test_safe_cracker_messages_fit(qtbot):
    from notcrypto.ui.games.safecracker import SLIP_TEXT
    w = make_window(qtbot)
    w.resize(900, 680)
    game = game_in_window(w, "safecracker")
    game.message.setText(SLIP_TEXT)
    qtbot.wait(5)
    check_text_fits(w, "slipped")


def test_loteria_messages_fit(qtbot):
    from notcrypto.games.loteria import CARDS
    w = make_window(qtbot)
    w.resize(900, 680)
    game = game_in_window(w, "loteria")
    game._timer.stop()
    game._say("That's not a line. Abuela shakes her head.")
    for c in CARDS:
        game.riddle.setText(c.riddle)
        qtbot.wait(1)
        check_text_fits(w, c.name)


def test_popups_fit(qtbot):
    from notcrypto.ui.dialogs import DecryptDialog, MasterChoiceDialog, MasterKeyDialog
    for d in (DecryptDialog(None, "y" * 90 + ".annoyed"), MasterKeyDialog(None, None, False),
              MasterKeyDialog(None, None, False, can_play=True), MasterChoiceDialog(None, True)):
        qtbot.addWidget(d)
        d.show()
        qtbot.wait(5)
        check_text_fits(d, type(d).__name__)


def test_no_emoji_anywhere_in_the_window(qtbot):
    w = make_window(qtbot)
    for game_id in GAME_WIDGETS:
        game_in_window(w, game_id)
    for x in [*w.findChildren(QLabel), *w.findChildren(QAbstractButton)]:
        assert not EMOJI.search(x.text()), x.text()


# Moving between screens ----------------------------------------------------------

def test_screens_fade_into_each_other(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "reduced", lambda: False)
    w = make_window(qtbot)
    qtbot.waitUntil(lambda: not w.stack.fading, timeout=2000)
    w.show_page("home")
    assert w.stack.fading and w.stack.currentWidget() is w.page("home")
    qtbot.waitUntil(lambda: not w.stack.fading, timeout=2000)


def test_you_can_click_the_new_screen_while_it_fades_in(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "reduced", lambda: False)
    w = make_window(qtbot)
    w.show_page("home")
    b = w.page("home").lock
    assert w.stack.fading
    assert w.stack.fade.testAttribute(Qt.WA_TransparentForMouseEvents)
    qtbot.mouseClick(b, Qt.LeftButton)
    assert w.stack.currentWidget() is w.page("lock")


def test_the_dial_turns_when_the_screen_changes(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "reduced", lambda: False)
    w = make_window(qtbot)
    w.show_page("home")
    home = w.page("home")
    start = home.dial_turn
    qtbot.waitUntil(lambda: not home.settling, timeout=3000)
    assert abs(home.dial_turn - start) == pytest.approx(3 * 3.6, abs=1.5)


def test_reduced_motion_means_no_fade_and_no_turning(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "reduced", lambda: True)
    w = make_window(qtbot)
    w.show_page("home")
    assert not w.stack.fading and not w.page("home").settling
