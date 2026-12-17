"""NC101's words and pictures: the welcome banner, the mascot, game names, the key sheet."""

from __future__ import annotations

from notcrypto.enigma import EnigmaSettings

BANNER = """\
╭────────────────────────────────────────────────────────────╮
│                                                            │
│      ✿  Welcome to Not-Cryptography 101!  ✿                │
│                                                            │
│      Military-grade* file locking, powered by misery.      │
│      * the military in question is a toddler with a stick  │
│                                                            │
╰────────────────────────────────────────────────────────────╯"""

MASCOT = """\
      ╭───────╮
      │ ◕   ◕ │   "hiii!! i scramble files :3
      │   ▿   │    and then i make your friends
      ╰─┬───┬─╯    play games until they cry"
        ╵   ╵"""

GAME_NAMES = {
    "runaway": "Runaway Button",
    "colorbynumber": "Color by Number",
    "piano": "On-Screen Piano",
    "pleasewait": "Please Wait",
    "minesweeper": "Minesweeper",
}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def key_sheet(settings: EnigmaSettings) -> str:
    plugs = "  ".join(f"{a:02X}/{b:02X}" for a, b in settings.plugboard[:8])
    more = len(settings.plugboard) - 8
    return (
        "── DAILY KEY SHEET (keep secret, or don't, it's in the file) ──\n"
        f"Walzenlage (rotors):      {' '.join(ROMAN[r] for r in settings.rotors)}\n"
        f"Ringstellung (rings):     {' '.join(f'{r:02X}' for r in settings.rings)}\n"
        f"Grundstellung (start):    {' '.join(f'{p:02X}' for p in settings.positions)}\n"
        f"Steckerverbindungen:      {plugs}  … +{more} more"
    )
