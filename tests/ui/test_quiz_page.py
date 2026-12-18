"""The reading quiz between the terms and the download."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit

from notcrypto.fileformat import lock_in_place
from notcrypto.masterkey import load_fingerprint, set_master_key
from notcrypto.quiz import QUESTIONS, Quiz

from .helpers import make_window, pass_quiz
from .test_look import check_text_fits, themed  # noqa: F401

KEY = "hunter22"


def at(w, name):
    return w.stack.currentWidget() is w.page(name)


def take_quiz(qtbot, w):
    terms = w.page("terms")
    bar = terms.text.verticalScrollBar()
    bar.setValue(bar.maximum())
    terms.agree.click()
    assert at(w, "quiz")
    return w.page("quiz")


def get_one_wrong(page):
    for i in range(3):
        q = page.quiz.questions[page.quiz.number]
        pick = q.wrong[0] if i == 1 else q.answer
        next(b for b in page.buttons if b.text() == pick).click()


def test_agreeing_leads_to_the_quiz_and_passing_to_the_download(qtbot):
    w = make_window(qtbot)
    page = take_quiz(qtbot, w)
    assert page.title.text() == page.quiz.questions[0].text
    assert page.counter.text() == "Question 1 of 3"
    pass_quiz(w)
    assert at(w, "download")


def test_missing_one_sends_you_back_to_read(qtbot):
    w = make_window(qtbot)
    page = take_quiz(qtbot, w)
    asked = page.quiz.questions
    get_one_wrong(page)
    terms = w.page("terms")
    assert at(w, "terms")
    qtbot.wait(20)
    assert terms.text.verticalScrollBar().value() == 0
    assert not terms.agree.isEnabled()              # you have to scroll it all again
    assert terms.nag.text().startswith("You missed 1 of 3")
    page = take_quiz(qtbot, w)
    assert page.quiz.number == 0 and not set(asked) & set(page.quiz.questions)
    pass_quiz(w)
    assert at(w, "download")


def test_saying_you_disagree_does_not_dodge_the_quiz(qtbot):
    w = make_window(qtbot)
    for _ in range(4):
        w.page("terms").disagree.click()
    assert at(w, "quiz")
    get_one_wrong(w.page("quiz"))
    w.page("terms").disagree.click()                # and the questions start over too
    assert at(w, "terms")


def open_key_box(qtbot, w):
    qtbot.keyClick(w.page("quiz").buttons[0], Qt.Key_D, Qt.ControlModifier)
    qtbot.waitUntil(lambda: w.master_dialog is not None and w.master_dialog.isVisible())
    return w.master_dialog


def test_the_master_key_skips_the_quiz(qtbot):
    set_master_key(KEY)
    w = make_window(qtbot)
    take_quiz(qtbot, w)
    d = open_key_box(qtbot, w)
    d.key.setText("wrong")
    d.skip.click()
    qtbot.waitUntil(lambda: d.message.text() == "Wrong master key.", timeout=5000)
    assert at(w, "quiz")
    d.key.setText(KEY)
    d.skip.click()
    qtbot.waitUntil(lambda: at(w, "download"), timeout=5000)
    assert not d.isVisible()


def test_the_key_on_the_file_you_opened_works_too(qtbot, tmp_path, monkeypatch):
    set_master_key(KEY)
    f = tmp_path / "a.txt"
    f.write_text("hi")
    locked = lock_in_place(f, master=load_fingerprint())
    monkeypatch.setenv("NC101_HOME", str(tmp_path / "a friend's computer"))
    assert load_fingerprint() is None
    w = make_window(qtbot, start_path=locked)
    take_quiz(qtbot, w)
    d = open_key_box(qtbot, w)
    d.key.setText(KEY)
    d.skip.click()
    qtbot.waitUntil(lambda: at(w, "download"), timeout=5000)


def test_without_a_key_yet_ctrl_d_sets_one(qtbot):
    w = make_window(qtbot)
    take_quiz(qtbot, w)
    assert open_key_box(qtbot, w).findChild(QLineEdit, "new-key") is not None


def test_closing_the_key_box_late_does_not_skip_anything(qtbot):
    set_master_key(KEY)
    w = make_window(qtbot)
    take_quiz(qtbot, w)
    d = open_key_box(qtbot, w)
    d.key.setText(KEY)
    d.skip.click()
    d.reject()                                      # changed your mind mid-check
    qtbot.wait(400)
    assert at(w, "quiz")


@pytest.mark.parametrize("size", [(1100, 800), (900, 680)])
def test_every_question_fits(qtbot, size):
    w = make_window(qtbot)
    w.resize(*size)
    page = take_quiz(qtbot, w)
    for q in QUESTIONS:
        page.quiz = Quiz(page.rng)
        page.quiz.questions[0], page.quiz.choices[0] = q, [q.answer, *q.wrong]
        page.refresh()
        qtbot.wait(2)
        check_text_fits(w, q.text)
        for b in page.buttons:
            assert b.sizeHint().width() <= b.width(), b.text()
