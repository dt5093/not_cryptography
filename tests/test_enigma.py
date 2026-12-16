import os
import random
import time

from notcrypto.enigma import (
    REFLECTOR,
    ROTOR_WIRINGS,
    EnigmaSettings,
    random_settings,
    scramble,
)


def test_round_trip():
    for seed in range(20):
        s = random_settings(random.Random(seed))
        d = os.urandom(5000)
        assert scramble(scramble(d, s), s) == d


def test_no_byte_maps_to_itself():
    s = random_settings(random.Random(1))
    for b in (0, 65, 255):
        assert b not in scramble(bytes([b] * 1000), s)


def test_actually_scrambles():
    s = random_settings(random.Random(2))
    d = b"hello world" * 100
    assert scramble(d, s) != d
    assert len(set(scramble(b"A" * 1000, s))) > 50


def test_reflector_is_involution():
    for i in range(256):
        assert REFLECTOR[REFLECTOR[i]] == i
        assert REFLECTOR[i] != i


def test_rotor_wirings_are_permutations():
    assert len(ROTOR_WIRINGS) == 8
    for w in ROTOR_WIRINGS:
        assert sorted(w) == list(range(256))


def test_settings_dict_round_trip():
    s = random_settings(random.Random(3))
    assert EnigmaSettings.from_dict(s.to_dict()) == s
    assert len(set(s.rotors)) == 3
    assert len(s.plugboard) == 64


def test_one_megabyte_under_5s():
    s = random_settings(random.Random(4))
    d = os.urandom(1024 * 1024)
    t = time.perf_counter()
    assert scramble(scramble(d, s), s) == d
    assert time.perf_counter() - t < 5
