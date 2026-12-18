"""NC101's words: the welcome text, what the mascot says, game names, the key sheet."""

from __future__ import annotations

from notcrypto.enigma import EnigmaSettings

WELCOME = "Welcome to\nNot-Cryptography\n101!"
TAGLINE = "Military-grade file locking, powered by misery."
MASCOT_SAYS = "hiii!! i scramble files :3\nand then i make your friends\nplay games until they cry"

GAME_NAMES = {
    "safecracker": "Safe Cracker",
    "colorbynumber": "Color by Number",
    "piano": "On-Screen Piano",
    "pleasewait": "Please Wait",
    "minesweeper": "Minesweeper",
    "loteria": "Lotería",
}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def key_sheet(settings: EnigmaSettings) -> str:
    plugs = "  ".join(f"{a:02X}/{b:02X}" for a, b in settings.plugboard[:6])
    more = len(settings.plugboard) - 6
    return "\n".join([
        "Daily key sheet (keep secret, or don't, it's in the file)",
        "",
        f"Walzenlage (rotors)     {' '.join(ROMAN[r] for r in settings.rotors)}",
        f"Ringstellung (rings)    {' '.join(f'{r:02X}' for r in settings.rings)}",
        f"Grundstellung (start)   {' '.join(f'{p:02X}' for p in settings.positions)}",
        "Steckerverbindungen",
        f"{plugs}",
        f"+{more} more",
    ])
