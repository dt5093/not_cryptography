"""A byte-level Enigma machine: the WW2 design, widened from 26 letters to 256 bytes.

Plugboard -> three rotors -> reflector -> back through the rotors -> plugboard,
with the original stepping (including the middle rotor's double-step).
Like the real thing, it is its own inverse: same settings in, original bytes out.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

_wiring_rng = random.Random(1918)
ROTOR_WIRINGS: list[list[int]] = []
for _ in range(8):
    _w = list(range(256))
    _wiring_rng.shuffle(_w)
    ROTOR_WIRINGS.append(_w)
NOTCHES: list[int] = [_wiring_rng.randrange(256) for _ in range(8)]
_ROTOR_INVERSES: list[list[int]] = []
for _w in ROTOR_WIRINGS:
    _inv = [0] * 256
    for _i, _o in enumerate(_w):
        _inv[_o] = _i
    _ROTOR_INVERSES.append(_inv)

_refl_order = list(range(256))
random.Random(1926).shuffle(_refl_order)
REFLECTOR: list[int] = [0] * 256
for _a, _b in zip(_refl_order[0::2], _refl_order[1::2]):
    REFLECTOR[_a] = _b
    REFLECTOR[_b] = _a

PLUG_PAIRS = 64


@dataclass(frozen=True)
class EnigmaSettings:
    rotors: tuple[int, int, int]  # left, middle, right (indices into ROTOR_WIRINGS)
    rings: tuple[int, int, int]
    positions: tuple[int, int, int]
    plugboard: tuple[tuple[int, int], ...]

    def to_dict(self) -> dict:
        return {
            "rotors": list(self.rotors),
            "rings": list(self.rings),
            "positions": list(self.positions),
            "plugboard": [list(p) for p in self.plugboard],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "EnigmaSettings":
        def triple(key: str, hi: int) -> tuple[int, int, int]:
            v = d[key]
            if len(v) != 3 or not all(isinstance(x, int) and 0 <= x < hi for x in v):
                raise ValueError(f"bad {key}")
            return (v[0], v[1], v[2])

        rotors = triple("rotors", len(ROTOR_WIRINGS))
        if len(set(rotors)) != 3:
            raise ValueError("rotors must be distinct")
        plug = tuple((int(a), int(b)) for a, b in d["plugboard"])
        seen = [x for p in plug for x in p]
        if len(seen) != len(set(seen)) or not all(0 <= x < 256 for x in seen):
            raise ValueError("bad plugboard")
        return cls(rotors, triple("rings", 256), triple("positions", 256), plug)


def random_settings(rng: random.Random) -> EnigmaSettings:
    rotors = tuple(rng.sample(range(len(ROTOR_WIRINGS)), 3))
    rings = tuple(rng.randrange(256) for _ in range(3))
    positions = tuple(rng.randrange(256) for _ in range(3))
    values = rng.sample(range(256), PLUG_PAIRS * 2)
    plug = tuple((values[i], values[i + 1]) for i in range(0, len(values), 2))
    return EnigmaSettings(rotors, rings, positions, plug)  # type: ignore[arg-type]


def _core_table(left: int, mid: int, l_off: int, m_off: int) -> list[int]:
    """Middle rotor -> left rotor -> reflector -> left inverse -> middle inverse."""
    lw, li = ROTOR_WIRINGS[left], _ROTOR_INVERSES[left]
    mw, mi = ROTOR_WIRINGS[mid], _ROTOR_INVERSES[mid]
    table = []
    for c in range(256):
        c = (mw[(c + m_off) & 255] - m_off) & 255
        c = (lw[(c + l_off) & 255] - l_off) & 255
        c = REFLECTOR[c]
        c = (li[(c + l_off) & 255] - l_off) & 255
        c = (mi[(c + m_off) & 255] - m_off) & 255
        table.append(c)
    return table


def scramble(data: bytes, settings: EnigmaSettings) -> bytes:
    left, mid, right = settings.rotors
    l_ring, m_ring, r_ring = settings.rings
    l_pos, m_pos, r_pos = settings.positions
    plug = list(range(256))
    for a, b in settings.plugboard:
        plug[a], plug[b] = b, a
    rw, ri = ROTOR_WIRINGS[right], _ROTOR_INVERSES[right]
    r_notch, m_notch = NOTCHES[right], NOTCHES[mid]

    core = _core_table(left, mid, l_pos - l_ring, m_pos - m_ring)
    out = bytearray(len(data))
    for i, b in enumerate(data):
        # Stepping, with the middle rotor's double-step.
        if m_pos == m_notch:
            m_pos = (m_pos + 1) & 255
            l_pos = (l_pos + 1) & 255
            core = _core_table(left, mid, l_pos - l_ring, m_pos - m_ring)
        elif r_pos == r_notch:
            m_pos = (m_pos + 1) & 255
            core = _core_table(left, mid, l_pos - l_ring, m_pos - m_ring)
        r_pos = (r_pos + 1) & 255
        off = r_pos - r_ring

        c = plug[b]
        c = (rw[(c + off) & 255] - off) & 255
        c = core[c]
        c = (ri[(c + off) & 255] - off) & 255
        out[i] = plug[c]
    return bytes(out)
