# Not-Cryptography 101

File "encryption" where the lock is six infuriating mini-games.

Lock a file, send the `.annoyed` result to a friend, and watch them suffer through:

1. **Safe Cracker**: turn the dial right, left, right. A click and a wobble mean you're on the number. Go one past and start over. 90 seconds.
2. **Color by Number**: 800 cells, 10 colors, several of them basically the same color.
3. **On-Screen Piano**: play a mystery melody from an unhelpful hint. One wrong note and you start over.
4. **Please Wait**: wait an hour, or drag a heavy, slippery needle to FINISH.
5. **Minesweeper**: Google rules, 24×20, 99 mines (Google's Hard).
6. **Lotería**: mark every called card on your 5×4 tabla and get a line before Abuela does. Miss a call and you lose.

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

A window opens (it's drawn with Qt, via PySide6). You'll want a mouse.

## Is this secure?

No. Files really are scrambled with a byte-level Enigma machine (plugboard, three rotors,
reflector, double-stepping), but the machine settings are stored inside the `.annoyed` file.
Since v2.0.2 that part (and the file's name) is scrambled too, so opening a locked file in a
text editor shows only noise. The key for that layer ships inside the app, though, so the
games are still the only thing standing between your friend and the file. Anyone who reads
this code can skip them.

Locking replaces the original with its `.annoyed` version, but only after checking that the
locked copy unscrambles back to exactly the same bytes. Unlocking never overwrites an existing
file; if the name is taken you get `name (unlocked).ext`.

## Desktop extras

The packaged app (`NC101.app` on Mac, the `.exe` on Windows) sets these up the first time it opens:

- Right-click any file → **Encrypt with NC101** (Mac: under **Quick Actions**) locks it instantly.
- Double-clicking an `.annoyed` file asks whether to de-encrypt it now, then opens the games.
- Ctrl+D anywhere in the window opens the secret master key box. With no file picked, the key also lets
  you just play any one of the six minigames.

To regenerate the icon: `pip install pillow && python scripts/make_icon.py`.

## Tests

```bash
.venv/bin/pytest
```

## Sharing with friends

Friends don't need Python. Each build is a single double-clickable app, zipped together with
`HOW TO OPEN.md` (a copy of [FRIENDS.md](FRIENDS.md)).

- **This computer's OS:** `pip install -r requirements-build.txt`, then `python scripts/build.py`
  → `dist/NotCryptography-<OS>-<chip>.zip` (on Mac it contains `NC101.app`)
- **Windows, Mac and Linux at once:** push this repo to GitHub and run the
  "Build friend-ready apps" workflow from the Actions tab (or push a tag like `v1.0` to publish
  a Release with all three zips attached).

Send your friend the zip for their computer plus the `.annoyed` file.

## Music

Press **M** (or the speaker button in the corner) to mute; NC101 remembers.

- Menus and Please Wait: [Bossa Nova](https://opengameart.org/content/bossa-nova) by Joth (CC0)
- The games: [Flowerbed Fields [Loop]](https://opengameart.org/content/flowerbed-fields-loop)
  by Zane Little Music (CC0)
- Lotería: an original mariachi loop, composed in code by `scripts/make_music.py`
- The piano game: a real Steinway grand, from the
  [Versilian Community Sample Library](https://github.com/sgossner/VCSL) (CC0), trimmed to the
  game's 17 keys by `scripts/make_piano.py`

- The Lotería caller: every card is called out loud by "Alex", a voice from
  [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache-2.0), recorded once into
  `assets/loteria/calls/`. The music dips while he talks, and mute silences him too.
- Sound effects (clicks, bolts, flags, beans, the boom): made from scratch in code
  (`notcrypto/sounds.py`), so there are no recordings to credit

Both CC0 tracks are converted to mono 22 kHz WAV in `assets/music/`. Credit isn't required for
CC0, but they earned it.

## Look

The window is a vault door: an engraved dial, one panel of frosted glass, and no emoji. If your
computer is set to reduce motion, screens change instantly.

- Fonts: [Archivo](https://github.com/Omnibus-Type/Archivo),
  [Instrument Sans](https://github.com/Instrument/instrument-sans) and
  [Martian Mono](https://github.com/evilmartians/mono), all under the SIL Open Font License
  (the license texts are in `assets/fonts/`)
- Lotería cards: 54 original drawings in `assets/loteria/cards/`, AI-generated for NC101 with
  Superdesign in the spirit of the classic deck
- Icons: drawn in code (`notcrypto/ui/icons.py`)

`python scripts/screenshots.py FOLDER` saves a picture of every screen at two window sizes.

## License

MIT — see [LICENSE](LICENSE). Do whatever you like with it; just keep the notice.

The window is drawn with [Qt for Python (PySide6)](https://doc.qt.io/qtforpython/), used under the
LGPL-3.0; it ships as separate, replaceable libraries inside the app.
