"""The reading quiz after the terms: three questions, and every answer is in the text."""

from __future__ import annotations

import random
from dataclasses import dataclass

from notcrypto.terms import DISPUTES_CLAUSE

ASKED = 3


@dataclass(frozen=True)
class Question:
    text: str
    answer: str
    wrong: tuple[str, str, str]
    proof: str      # the words in the terms that settle it


QUESTIONS = [
    Question("You paint 798 cells correctly. What is that?", "A fail",
             ("A pass", "Basically 100%", "Good enough for Abuela"), "798 cells correctly painted is a fail"),
    Question("Who took the difficulty setting?", "Abuela",
             ("Mateo", "Don Chuy", "Alan Turing"), "Abuela took it"),
    Question("How many tablas does Abuela play?", "Three",
             ("One", "Two", "Five"), "Abuela plays three tablas"),
    Question("What is Mateo doing?", "Trying his best, and not trying",
             ("Cheating", "Asking about your compadre", "Winning"), "Mateo is not trying"),
    Question("Whose laws govern this agreement?", "The Kingdom of Mild Inconvenience",
             ("The Kingdom of Severe Annoyance", "The Republic of Mines", "Abuela's house"),
             "Kingdom of Mild Inconvenience"),
    Question("How are disputes resolved?", "Best of three Minesweeper boards",
             ("A round of Lotería", "A duel at the piano", "Small claims court"),
             "best two out of three Minesweeper boards"),
    Question("Disputing which clause gets you a fourth Minesweeper board?", f"Clause {DISPUTES_CLAUSE}",
             tuple(f"Clause {DISPUTES_CLAUSE + n}" for n in (-1, 1, -20)),
             f"Disputing clause {DISPUTES_CLAUSE} is grounds"),
    Question("The progress bar goes backwards. What is that?", "A feature",
             ("A bug", "A warning", "Your fault"), "going backwards is a feature"),
    Question("What are the mines not?", "Sorry",
             ("Real", "Hidden", "Fair"), "Mines are not sorry"),
    Question("How many letters does this Enigma machine have?", "256",
             ("26", "128", "512"), "widened to 256 letters"),
    Question("How long would Alan Turing need to break this?", "An afternoon",
             ("Nine minutes", "A week", "He couldn't"), "broken this in an afternoon"),
    Question("What is described as “mercy”?", "Being sent back one game",
             ("Skipping a game", "An easier board", "A longer clock"), "described as \"mercy.\""),
    Question("How long does the safe give you?", "90 seconds",
             ("60 seconds", "Two minutes", "As long as you need"), "It has 90 seconds"),
    Question("Part of these terms is unenforceable. What replaces it?", "A harder Minesweeper",
             ("Nothing", "A shorter sentence", "A second piano"), "replaced by a harder Minesweeper"),
    Question("Where may the Software stall for dramatic effect?", "At 99%",
             ("At 50%", "At 98%", "At 100%"), "stall at 99%"),
    Question("What refund are you entitled to?", "None",
             ("Half", "Store credit", "One free mine"), "Still no refunds"),
    Question("What will the Software judge?", "Your piano playing",
             ("Your handwriting", "Your file names", "Your friends"), "judge your piano playing"),
    Question("What was the easiest part?", "Reading the terms",
             ("Minesweeper", "The safe", "This quiz"), "That was the easiest part"),
]


class Quiz:
    """One sitting. A new one never repeats the questions you just had."""

    def __init__(self, rng: random.Random, avoid: list[Question] = ()) -> None:
        self.questions = rng.sample([q for q in QUESTIONS if q not in avoid], ASKED)
        self.choices = [rng.sample([q.answer, *q.wrong], 4) for q in self.questions]
        self.answers: list[str] = []

    @property
    def number(self) -> int:
        """Which question you're on, from 0."""
        return len(self.answers)

    @property
    def done(self) -> bool:
        return self.number >= ASKED

    def answer(self, choice: str) -> None:
        if not self.done:
            self.answers.append(choice)

    @property
    def missed(self) -> int:
        return sum(a != q.answer for a, q in zip(self.answers, self.questions))
