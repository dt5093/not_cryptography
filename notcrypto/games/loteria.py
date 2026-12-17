"""Lotería: 54 cards, a 5-high by 4-across tabla, and three neighbors who are not equal.

You lose only by missing a call (or shouting ¡Lotería! with no line). If a neighbor wins
the round, a fresh round is dealt.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Card:
    name: str
    picture: str  # an emoji: our own pictures, not the classic printed art
    riddle: str   # a caller's line, written for NC101


CARDS: list[Card] = [
    Card("El Gallo", "🐓", "Up before the sun and telling everyone."),
    Card("El Diablito", "😈", "Little horns, big plans."),
    Card("La Dama", "💃", "Dressed to the nines and knows it."),
    Card("El Catrín", "🎩", "Top hat, no money."),
    Card("El Paraguas", "☂️", "Only useful when it's raining."),
    Card("La Sirena", "🧜‍♀️", "Half the time she's a fish."),
    Card("La Escalera", "🪜", "Step by step, never skip one."),
    Card("La Botella", "🍾", "Pop it at the party."),
    Card("El Barril", "🛢️", "Round, heavy and full of something."),
    Card("El Árbol", "🌳", "It grows where it was planted."),
    Card("El Melón", "🍈", "Sweet inside, boring outside."),
    Card("El Valiente", "🗡️", "Brave until he isn't."),
    Card("El Gorrito", "🧢", "Keeps the sun off your head."),
    Card("La Muerte", "⚰️", "Comes for everyone eventually."),
    Card("La Pera", "🍐", "Not quite an apple."),
    Card("La Bandera", "🚩", "Wave it so everyone sees."),
    Card("El Bandolón", "🎸", "Strum it till the neighbors complain."),
    Card("El Violoncello", "🎻", "Big fiddle, low voice."),
    Card("La Garza", "🦩", "Stands on one leg all day."),
    Card("El Pájaro", "🐦", "Sings at your window at 6 a.m."),
    Card("La Mano", "✋", "Five fingers, no secrets."),
    Card("La Bota", "👢", "Walks a mile, never complains."),
    Card("La Luna", "🌙", "Only works the night shift."),
    Card("El Cotorro", "🦜", "Repeats everything you say."),
    Card("El Borracho", "🥴", "One more and he goes home."),
    Card("El Corazón", "❤️", "Don't break it, it's the only one."),
    Card("La Sandía", "🍉", "Green outside, red inside, seeds everywhere."),
    Card("El Tambor", "🥁", "Hit it and it answers."),
    Card("El Camarón", "🦐", "Fall asleep and the current takes you."),
    Card("Las Jaras", "🏹", "Arrows that never miss. Usually."),
    Card("El Músico", "🎺", "Plays for tips."),
    Card("La Araña", "🕷️", "Builds a house with no hands."),
    Card("El Soldado", "💂", "Stands still for hours."),
    Card("La Estrella", "⭐", "Shines but never pays rent."),
    Card("El Cazo", "🍲", "Something good is cooking."),
    Card("El Mundo", "🌎", "Everyone lives here."),
    Card("El Elote", "🌽", "With chile, lime and mayo."),
    Card("El Nopal", "🌵", "Prickly outside, tasty inside."),
    Card("El Alacrán", "🦂", "Check your boots first."),
    Card("La Rosa", "🌹", "Pretty, but watch the thorns."),
    Card("La Calavera", "☠️", "Smiling with no reason to."),
    Card("La Campana", "🔔", "Rings and everybody runs."),
    Card("El Cantarito", "🏺", "Cool water from clay."),
    Card("El Venado", "🦌", "Fast legs, big ears."),
    Card("El Sol", "☀️", "Works all day, never late."),
    Card("La Corona", "👑", "Heavy is the head."),
    Card("La Chalupa", "🛶", "Rowing through the canals."),
    Card("El Pino", "🌲", "Green all year round."),
    Card("El Pescado", "🐟", "The one that got away."),
    Card("La Palma", "🌴", "Waving at the beach."),
    Card("La Maceta", "🪴", "A garden that fits on a windowsill."),
    Card("El Arpa", "🪕", "Strings that sing."),
    Card("La Rana", "🐸", "Jumps when you least expect it."),
    Card("La Piñata", "🪅", "Hit it till it gives up the candy."),
]

ROWS, COLS = 5, 4  # 5 high, 4 across

Cell = tuple[int, int]  # (row, col)


def lines() -> list[set[Cell]]:
    """Every winning line: the 5 rows of 4, the 4 columns of 5, and the four corners."""
    rows = [{(r, c) for c in range(COLS)} for r in range(ROWS)]
    cols = [{(r, c) for r in range(ROWS)} for c in range(COLS)]
    corners = [{(0, 0), (0, COLS - 1), (ROWS - 1, 0), (ROWS - 1, COLS - 1)}]
    return rows + cols + corners


_LINES = lines()


@dataclass
class Board:
    cards: list[list[int]]  # indexes into CARDS
    marked: set[Cell] = field(default_factory=set)

    @classmethod
    def deal(cls, rng: random.Random) -> "Board":
        picks = rng.sample(range(len(CARDS)), ROWS * COLS)
        return cls([picks[r * COLS:(r + 1) * COLS] for r in range(ROWS)])

    def where(self, card: int) -> Cell | None:
        for r, row in enumerate(self.cards):
            if card in row:
                return (r, row.index(card))
        return None

    def has_line(self) -> bool:
        return any(line <= self.marked for line in _LINES)


# The neighbors -------------------------------------------------------------------

MATEO_LINES = ["is this gonna take long", "wait which one was that", "abuela my phone is at 4%",
               "can we get tacos after", "bro what's a bandolón"]
CHUY_LINES = ["¿y tu compadre?", "did you hear about Lupe's cousin?", "the price of eggs, ¡no!",
              "that game Sunday, ¡qué partido!", "my nephew's wedding, ay"]
CHAT_CALLS = 3  # how many calls Don Chuy misses once he gets talking


@dataclass
class Opponent:
    name: str
    board_count: int
    shout_delay: float        # seconds after a call before they shout ¡Lotería!
    miss_rate: float = 0.0    # chance to miss a card that's on one of their boards
    chat_chance: float = 0.0  # chance per call to start gossiping (and miss CHAT_CALLS calls)
    chatter: tuple[str, ...] = ()
    boards: list[Board] = field(default_factory=list)
    chatting: int = 0
    line: str = ""            # what's in their speech bubble right now

    def deal(self, rng: random.Random) -> None:
        self.boards = [Board.deal(rng) for _ in range(self.board_count)]
        self.chatting, self.line = 0, ""

    def hear(self, card: int, rng: random.Random) -> None:
        if self.chatting:
            self.chatting -= 1
            return
        if self.chat_chance:
            self.line = ""
        for b in self.boards:
            cell = b.where(card)
            if cell is None:
                continue
            if rng.random() < self.miss_rate:
                if self.chatter:
                    self.line = rng.choice(self.chatter)
                continue
            b.marked.add(cell)
        if self.chat_chance and rng.random() < self.chat_chance:
            self.chatting = CHAT_CALLS
            self.line = rng.choice(self.chatter)

    def has_line(self) -> bool:
        return any(b.has_line() for b in self.boards)


def neighbors() -> list[Opponent]:
    return [
        Opponent("Mateo", 1, shout_delay=2.6, miss_rate=0.4, chatter=tuple(MATEO_LINES)),
        Opponent("Don Chuy", 2, shout_delay=1.8, chat_chance=0.12, chatter=tuple(CHUY_LINES)),
        Opponent("Abuela", 3, shout_delay=1.0),
    ]


# A game ------------------------------------------------------------------------

class LoteriaGame:
    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.opponents = neighbors()
        self.round = 0
        self.new_round()

    def new_round(self) -> None:
        self.round += 1
        self.you = Board.deal(self.rng)
        for o in self.opponents:
            o.deal(self.rng)
        self.deck = list(range(len(CARDS)))
        self.rng.shuffle(self.deck)
        self.called: list[int] = []
        self.current: int | None = None

    def call(self) -> str:
        """Call the next card. Returns "missed" (you left the last call unmarked, so nothing
        is drawn), "empty" (deck ran out) or "called"."""
        if self.current is not None:
            cell = self.you.where(self.current)
            if cell is not None and cell not in self.you.marked:
                return "missed"
        if not self.deck:
            return "empty"
        self.current = self.deck.pop()
        self.called.append(self.current)
        for o in self.opponents:
            o.hear(self.current, self.rng)
        return "called"

    def mark(self, row: int, col: int) -> bool:
        if self.you.cards[row][col] not in self.called:
            return False
        self.you.marked.add((row, col))
        return True

    def you_have_line(self) -> bool:
        return self.you.has_line()

    def opponent_winners(self) -> list[Opponent]:
        return [o for o in self.opponents if o.has_line()]
