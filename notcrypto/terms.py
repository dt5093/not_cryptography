"""Legal text. Not legally binding. Emotionally binding."""

_CLAUSES = [
    "Not-Cryptography 101 (\"the Software\") is not cryptography. You were warned in the name.",
    "By scrolling this far you have already agreed to roughly half of these terms.",
    "The Software may, at its sole discretion, be extremely annoying.",
    "You agree that the slider was correct and you were wrong.",
    "There are six games. You must beat all six games. Five was considered too kind.",
    "You acknowledge that the safe can hear you breathing. It cannot. Turn the dial anyway.",
    "One notch past the number counts as past the number. The dial does not do \"close enough.\"",
    "Any resemblance between the three pinks is purely intentional.",
    "The Software does not have ears, yet it will judge your piano playing.",
    "You waive all rights to say \"that's not fair\" during Minesweeper. It has 99 mines. It's fair.",
    "Mines are not sorry.",
    "\"Please wait\" means please wait. \"Or drag the needle\" means please wait, but with effort.",
    "The Software is not responsible for keyboards thrown in frustration.",
    "The Software is also not responsible for keyboards thrown in triumph.",
    "Your file is in there somewhere. Probably. It's fine.",
    "You agree not to read the source code to cheat. (You could. We'd be disappointed.)",
    "The Enigma machine used herein has been widened to 256 letters and is very proud of itself.",
    "Alan Turing would have broken this in an afternoon. You will not.",
    "The fake download is fake. The packs it downloads are also fake. Your suffering is real.",
    "The Software may stall at 99% for dramatic effect.",
    "You agree that 99% is basically 100% except when it isn't.",
    "If you lose a game you will be sent back one game. This is described as \"mercy.\"",
    "There is no difficulty setting. There was. Abuela took it.",
    "You accept that the hint will be a riddle.",
    "You accept that the mercy sheet exists, and that needing it is between you and the piano.",
    "The Software reserves the right to be smug about it.",
    "The mascot is not available for comment.",
    "The mascot is one of five pictures you may be asked to paint, cell by cell, in three pinks.",
    "You agree that 798 cells correctly painted is a fail. All 800, or nothing.",
    "The only clock belongs to the safe. It has 90 seconds and does not care about you.",
    "Lotería is played against Mateo, Don Chuy and Abuela. This is not a fair fight, and it was never meant to be.",
    "Abuela plays three tablas. You play one. Abuela has been doing this since before you were born.",
    "Mateo is trying his best. Mateo is not trying.",
    "Don Chuy will miss calls while asking about your compadre. You may not.",
    "Missing a called card is a loss. Shouting \"¡Lotería!\" with no line is a loss and a disappointment to Abuela.",
    "Any feelings of accomplishment are provided \"as is\" without warranty of any kind.",
    "The person who sent you this file thinks you are smart and capable. Or they hate you.",
    "Your original file was never harmed in the making of this lock. Only your patience.",
    "The Software will never overwrite your files. It is annoying, not evil.",
    "This agreement is governed by the laws of the Kingdom of Mild Inconvenience.",
    "Disputes will be resolved by best two out of three Minesweeper boards.",
    "Disputing clause {DISPUTES} is grounds for a fourth Minesweeper board.",
    "You agree that the progress bar going backwards is a feature.",
    "You agree that features are just bugs with good PR.",
    "You confirm that you are at least old enough to be this frustrated.",
    "You acknowledge that clicking \"I do not agree\" will not be respected.",
    "No refunds. You did not pay anything. Still no refunds.",
    "If any part of these terms is found unenforceable, it will be replaced by a harder Minesweeper.",
    "These terms may change at any time, including right now. They didn't. Or did they.",
    "There will be a quiz. Three questions. Miss one and you get to read all of this again.",
    "Congratulations on reading this far. That was the easiest part.",
]

DISPUTES_CLAUSE = next(i for i, c in enumerate(_CLAUSES, 1) if c.startswith("Disputes"))
_CLAUSES = [c.replace("{DISPUTES}", str(DISPUTES_CLAUSE)) for c in _CLAUSES]

TERMS_TEXT = "TERMS & CONDITIONS OF NOT-CRYPTOGRAPHY 101\n\n" + "\n\n".join(
    f"{i}. {c}" for i, c in enumerate(_CLAUSES, 1)
) + "\n\n— END OF TERMS. The Agree button is now awake. —"

PACK_NAMES = [
    "regret_assets_v2.pak",
    "safe_stethoscope.dll",
    "pinks_that_are_the_same.icc",
    "mystery_melodies_unhelpful.mid",
    "heavy_needle_physics.bin",
    "99_mines_freshly_buried.map",
    "smug_mascot_and_four_friends_hd.png",
    "abuela_focus_mode.exe",
    "loteria_beans_x54.bag",
    "your_patience.tmp",
]

DISAGREE_PROMPTS = [
    "Are you sure?",
    "Really sure?",
    "Like, legally sure?",
]
