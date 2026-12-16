# Not-Cryptography 101

File "encryption" where the lock is five infuriating mini-games.

Lock a file, send the `.annoyed` result to a friend, and watch them suffer through:

1. **Runaway Button**: click DECRYPT. It teleports whenever your mouse gets close.
2. **Color by Number**: 800 cells, 10 colors, several of them basically the same color.
3. **On-Screen Piano**: play a mystery melody from an unhelpful hint. One wrong note and you start over.
4. **Please Wait**: wait an hour, or drag a heavy, slippery needle to FINISH.
5. **Minesweeper**: 31×31, 198 mines.

The games come in random order. Lose one and you go back one.

## Install

Needs Python 3.10+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run

```bash
.venv/bin/python notcrypto.py
```

Or go straight to unlocking:

```bash
.venv/bin/python notcrypto.py "path/to/file.annoyed"
```

Make the terminal window at least **100×45** characters, and use a terminal with mouse support
(macOS Terminal, iTerm2, Windows Terminal, most Linux terminals).

## Is this secure?

No. Files really are scrambled with a byte-level Enigma machine (plugboard, three rotors,
reflector, double-stepping), but the machine settings are stored inside the `.annoyed` file.
The games are the only thing standing between your friend and the file. Anyone who reads
this code can skip them.

Locking never touches your original file, and unlocking never overwrites anything.

## Tests

```bash
.venv/bin/pytest
```

## Sharing with friends

Friends don't need Python. Each build is a single double-clickable app, zipped together with
`HOW TO OPEN.md` (a copy of [FRIENDS.md](FRIENDS.md)).

- **This computer's OS:** `pip install -r requirements-build.txt`, then `python scripts/build.py`
  → `dist/NotCryptography-<OS>-<chip>.zip`
- **Windows, Mac and Linux at once:** push this repo to GitHub and run the
  "Build friend-ready apps" workflow from the Actions tab (or push a tag like `v1.0` to publish
  a Release with all three zips attached).

Send your friend the zip for their computer plus the `.annoyed` file.
