"""Lotería: 54 cards, a 5-high by 4-across tabla, and three neighbors who are not equal.

You lose only by missing a call (or shouting ¡Lotería! with no line). If a neighbor wins
the round, a fresh round is dealt.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Card:
    number: int   # the traditional number, printed in the corner (El Gallo is 1)
    name: str
    picture: str  # an emoji: our own pictures, not the classic printed art
    color: str    # the card's background, in the spirit of the classic deck
    riddle: str   # a caller's line, written for NC101


CARDS: list[Card] = [
    Card(1, "El Gallo", "🐓", "#fff4dc",
         "Up before the sun and telling everyone."),
    Card(2, "El Diablito", "😈", "#ffe14d",
         "Little horns, big plans."),
    Card(3, "La Dama", "💃", "#fff4dc",
         "Dressed to the nines and knows it."),
    Card(4, "El Catrín", "🎩", "#ffe14d",
         "Top hat, no money."),
    Card(5, "El Paraguas", "☂️", "#3f8fe0",
         "Only useful when it's raining."),
    Card(6, "La Sirena", "🧜‍♀️", "#a3dc8c",
         "Half the time she's a fish."),
    Card(7, "La Escalera", "🪜", "#4fb3f0",
         "Step by step, never skip one."),
    Card(8, "La Botella", "🍾", "#f7a8c8",
         "Pop it at the party."),
    Card(9, "El Barril", "🛢️", "#ffe14d",
         "Round, heavy and full of something."),
    Card(10, "El Árbol", "🌳", "#a9dcf7",
         "It grows where it was planted."),
    Card(11, "El Melón", "🍈", "#a9dcf7",
         "Sweet inside, boring outside."),
    Card(12, "El Valiente", "🗡️", "#3f8fe0",
         "Brave until he isn't."),
    Card(13, "El Gorrito", "🧢", "#ffe14d",
         "Keeps the sun off your head."),
    Card(14, "La Muerte", "⚰️", "#f7a8c8",
         "Comes for everyone eventually."),
    Card(15, "La Pera", "🍐", "#4fb3f0",
         "Not quite an apple."),
    Card(16, "La Bandera", "🚩", "#ffe14d",
         "Wave it so everyone sees."),
    Card(17, "El Bandolón", "🎸", "#3f8fe0",
         "Strum it till the neighbors complain."),
    Card(18, "El Violoncello", "🎻", "#fff4dc",
         "Big fiddle, low voice."),
    Card(19, "La Garza", "🦩", "#4fb3f0",
         "Stands on one leg all day."),
    Card(20, "El Pájaro", "🐦", "#a9dcf7",
         "Sings at your window at 6 a.m."),
    Card(21, "La Mano", "✋", "#a3dc8c",
         "Five fingers, no secrets."),
    Card(22, "La Bota", "👢", "#ffe14d",
         "Walks a mile, never complains."),
    Card(23, "La Luna", "🌙", "#3f8fe0",
         "Only works the night shift."),
    Card(24, "El Cotorro", "🦜", "#4fb3f0",
         "Repeats everything you say."),
    Card(25, "El Borracho", "🥴", "#c9b8f0",
         "One more and he goes home."),
    Card(26, "El Elote", "🌽", "#ffb36b",
         "With chile, lime and mayo."),
    Card(27, "El Corazón", "❤️", "#ffe14d",
         "Don't break it, it's the only one."),
    Card(28, "La Sandía", "🍉", "#ffe14d",
         "Green outside, red inside, seeds everywhere."),
    Card(29, "El Tambor", "🥁", "#4fb3f0",
         "Hit it and it answers."),
    Card(30, "El Camarón", "🦐", "#ffe14d",
         "Fall asleep and the current takes you."),
    Card(31, "Las Jaras", "🏹", "#4fb3f0",
         "Arrows that never miss. Usually."),
    Card(32, "El Músico", "🎺", "#c9b8f0",
         "Plays for tips."),
    Card(33, "La Araña", "🕷️", "#fff4dc",
         "Builds a house with no hands."),
    Card(34, "El Soldado", "💂", "#f7a8c8",
         "Stands still for hours."),
    Card(35, "La Estrella", "⭐", "#a9dcf7",
         "Shines but never pays rent."),
    Card(36, "El Cazo", "🍲", "#a9dcf7",
         "Something good is cooking."),
    Card(37, "El Mundo", "🌎", "#f7a8c8",
         "Everyone lives here."),
    Card(38, "La Piñata", "🪅", "#ffb36b",
         "Hit it till it gives up the candy."),
    Card(39, "El Nopal", "🌵", "#a9dcf7",
         "Prickly outside, tasty inside."),
    Card(40, "El Alacrán", "🦂", "#ffe14d",
         "Check your boots first."),
    Card(41, "La Rosa", "🌹", "#4fb3f0",
         "Pretty, but watch the thorns."),
    Card(42, "La Calavera", "☠️", "#f7a8c8",
         "Smiling with no reason to."),
    Card(43, "La Campana", "🔔", "#a9dcf7",
         "Rings and everybody runs."),
    Card(44, "El Cantarito", "🏺", "#fff4dc",
         "Cool water from clay."),
    Card(45, "El Venado", "🦌", "#c9b8f0",
         "Fast legs, big ears."),
    Card(46, "El Sol", "☀️", "#a9dcf7",
         "Works all day, never late."),
    Card(47, "La Corona", "👑", "#3f8fe0",
         "Heavy is the head."),
    Card(48, "La Chalupa", "🛶", "#a3dc8c",
         "Rowing through the canals."),
    Card(49, "El Pino", "🌲", "#a9dcf7",
         "Green all year round."),
    Card(50, "El Pescado", "🐟", "#4fb3f0",
         "The one that got away."),
    Card(51, "La Palma", "🌴", "#a9dcf7",
         "Waving at the beach."),
    Card(52, "La Maceta", "🪴", "#3f8fe0",
         "A garden that fits on a windowsill."),
    Card(53, "El Arpa", "🪕", "#a9dcf7",
         "Strings that sing."),
    Card(54, "La Rana", "🐸", "#a3dc8c",
         "Jumps when you least expect it."),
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
