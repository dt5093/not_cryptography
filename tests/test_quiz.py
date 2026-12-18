import random

import pytest

from notcrypto.quiz import ASKED, QUESTIONS, Quiz
from notcrypto.terms import TERMS_TEXT


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: q.text)
def test_every_answer_is_in_the_terms(q):
    assert q.proof in TERMS_TEXT
    assert len({q.answer, *q.wrong}) == 4


def test_the_terms_warn_you():
    assert "There will be a quiz" in TERMS_TEXT


def test_a_quiz_is_three_different_questions_with_the_answer_among_four():
    for seed in range(50):
        quiz = Quiz(random.Random(seed))
        assert len(set(quiz.questions)) == ASKED == 3
        for q, choices in zip(quiz.questions, quiz.choices):
            assert sorted(choices) == sorted([q.answer, *q.wrong])


def test_the_answer_moves_around():
    spots = {quiz.choices[0].index(quiz.questions[0].answer)
             for quiz in (Quiz(random.Random(s)) for s in range(60))}
    assert spots == {0, 1, 2, 3}


def test_the_next_quiz_asks_something_else():
    for seed in range(50):
        rng = random.Random(seed)
        first = Quiz(rng)
        assert not set(first.questions) & set(Quiz(rng, avoid=first.questions).questions)


def test_marking():
    quiz = Quiz(random.Random(1))
    quiz.answer(quiz.questions[0].answer)
    quiz.answer(quiz.questions[1].wrong[0])
    assert not quiz.done
    quiz.answer(quiz.questions[2].answer)
    assert quiz.done and quiz.missed == 1
