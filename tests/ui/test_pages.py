import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QLabel

from notcrypto.fileformat import EXTENSION, lock_file
from notcrypto.terms import DISAGREE_PROMPTS
from notcrypto.ui.pages import DownloadPage, DropZone, HomePage, LockPage, TermsPage, UnlockPage


def show(qtbot, w, size=(900, 680)):
    qtbot.addWidget(w)
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    return w


def test_agree_disabled_until_scrolled(qtbot):
    page = show(qtbot, TermsPage())
    bar = page.text.verticalScrollBar()
    assert bar.maximum() > 0, "terms should need scrolling at the minimum size"
    assert not page.agree.isEnabled()
    bar.setValue(bar.maximum())
    assert page.agree.isEnabled()
    with qtbot.waitSignal(page.accepted, timeout=1000):
        qtbot.mouseClick(page.agree, Qt.LeftButton)


def test_disagree_escalates_then_proceeds(qtbot):
    page = show(qtbot, TermsPage())
    fired = []
    page.accepted.connect(lambda: fired.append(True))
    for prompt in DISAGREE_PROMPTS:
        qtbot.mouseClick(page.disagree, Qt.LeftButton)
        assert page.disagree.text() == prompt
    assert fired == []
    qtbot.mouseClick(page.disagree, Qt.LeftButton)
    assert fired == [True]


def test_download_finishes_fast(qtbot):
    page = show(qtbot, DownloadPage(fast=True))
    with qtbot.waitSignal(page.done, timeout=3000):
        page.start()


def test_home_buttons(qtbot):
    page = show(qtbot, HomePage())
    for name, signal in (("lock", page.lock_clicked), ("unlock", page.unlock_clicked),
                         ("quit", page.quit_clicked)):
        with qtbot.waitSignal(signal, timeout=1000):
            qtbot.mouseClick(getattr(page, name), Qt.LeftButton)


def drop(zone, *paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    zone.dropEvent(QDropEvent(QPointF(10, 10), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))


def test_drop_emits_file_chosen(qtbot, tmp_path):
    zone = show(qtbot, DropZone("Drop it"))
    f = tmp_path / "it's ü.txt"
    f.write_text("hi")
    with qtbot.waitSignal(zone.file_chosen, timeout=1000) as sig:
        drop(zone, f)
    assert sig.args == [f]


def test_drop_of_two_files_is_ignored(qtbot, tmp_path):
    zone = show(qtbot, DropZone("Drop it"))
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text("1")
    b.write_text("2")
    got = []
    zone.file_chosen.connect(got.append)
    drop(zone, a, b)
    assert got == []


def lock_page(qtbot):
    return show(qtbot, LockPage())


def message(page):
    return page.findChild(QLabel, "message").text()


def test_lock_replaces_file_and_shows_keysheet(qtbot, tmp_path):
    page = lock_page(qtbot)
    f = tmp_path / "secret.txt"
    f.write_text("hello")
    page.choose(f)
    qtbot.waitUntil(lambda: not f.exists() and Path(str(f) + EXTENSION).exists(), timeout=5000)
    qtbot.waitUntil(lambda: "Locked" in message(page), timeout=5000)
    assert "Walzenlage" in page.findChild(QLabel, "keysheet").text()


def test_lock_odd_filename(qtbot, tmp_path):
    page = lock_page(qtbot)
    f = tmp_path / "it's a ünicode file.txt"
    f.write_text("hello")
    page.choose(f)
    qtbot.waitUntil(lambda: Path(str(f) + EXTENSION).exists() and not f.exists(), timeout=5000)


@pytest.mark.skipif(sys.platform == "win32", reason="chmod can't make a file unreadable on Windows")
def test_lock_unreadable_file_leaves_it_alone(qtbot, tmp_path):
    page = lock_page(qtbot)
    f = tmp_path / "locked-down.txt"
    f.write_text("hello")
    f.chmod(0)
    try:
        page.choose(f)
        qtbot.waitUntil(lambda: "Couldn't lock" in message(page), timeout=5000)
        assert f.exists()
        assert not Path(str(f) + EXTENSION).exists()
    finally:
        f.chmod(0o600)


def test_lock_already_locked_file_refused(qtbot, tmp_path):
    page = lock_page(qtbot)
    f = tmp_path / "a.txt"
    f.write_text("x")
    locked, _ = lock_file(f)
    page.choose(locked)
    qtbot.waitUntil(lambda: "already locked" in message(page), timeout=5000)
    assert locked.exists()


def test_unlock_bad_file_shows_error(qtbot, tmp_path):
    page = show(qtbot, UnlockPage())
    f = tmp_path / "plain.txt"
    f.write_text("not locked")
    got = []
    page.start_gauntlet.connect(got.append)
    page.choose(f)
    qtbot.waitUntil(lambda: "isn't an .annoyed file" in message(page), timeout=5000)
    assert got == []


def test_unlock_good_file_starts_gauntlet(qtbot, tmp_path):
    page = show(qtbot, UnlockPage())
    f = tmp_path / "a.txt"
    f.write_text("x")
    locked, _ = lock_file(f)
    with qtbot.waitSignal(page.start_gauntlet, timeout=5000) as sig:
        page.choose(locked)
    assert sig.args == [locked]


def test_home_shows_welcome_mascot_and_speech(qtbot):
    page = show(qtbot, HomePage())
    texts = " ".join(label.text() for label in page.findChildren(QLabel))
    assert "Welcome to Not-Cryptography 101!" in " ".join(texts.split())
    assert "Military-grade file locking, powered by misery." in texts
    assert "toddler" not in texts and "*" not in texts
    assert "i scramble files" in texts
    mascot = page.findChild(QLabel, "mascot")
    assert mascot.pixmap() is not None and not mascot.pixmap().isNull()
