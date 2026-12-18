# Not-Cryptography 101: Design

> **Update (v2.0):** the UI moved from the terminal (Textual) to its own window (Qt, via PySide6).
> The games' rules, the file format and the master key are unchanged. See
> `docs/superpowers/specs/2026-12-16-qt-window-design.md`.

## Intent
A joke "file encryption" tool. The lock is a gauntlet of six hard, infuriating
mini-games. You lock a file and send it to a friend. To get it back, they open
the app in their terminal and suffer.

The scrambling is a real cipher (a byte-level Enigma machine). But the machine
settings travel inside the file, so the real gate is the games. That isn't
security, and that's fine.

## Goals
- A terminal app (Python + Textual) that looks polished and cutesy, with mouse support.
- Lock any file into a `.annoyed` file, scrambled by an Enigma-style rotor machine.
- Unlock gives back the original file, **byte for byte identical**.
- **Always six games, and they're genuinely difficult.** No auto-passing,
  no difficulty that softens over time, and no guarantee that anyone can beat them.

## Non-goals
- Real security. The machine settings are stored in the file.
- Downloading real assets from the internet.

## Anti-goals
- **Ever corrupting or losing a file through a bug.** Locking never deletes the
  original. Unlocking never overwrites an existing file. A checksum confirms
  the round trip. (Losing access because you can't beat the games is the point.)

## Approaches considered
- **Python + Textual (chosen):** real-app look in the terminal, with mouse
  support. That support is needed for the safe dial, painting, minesweeper and the needle.
  Recipients need Python and a `pip install` (textual, numpy, sounddevice).
- Plain Python/curses: no install, but keyboard only and plainer.
- Node + Ink: weaker mouse support and needs Node. No advantage here.

## The experience
Run `python notcrypto.py` (or `python notcrypto.py path/to/file.annoyed`).

1. **Home screen:** "Welcome to Not-Cryptography 101!" on a frosted panel beside an
   engraved vault dial, with the mascot in the middle of it. Buttons: **Lock a file** / **Unlock a file** / **Quit**.
2. **Terms & Conditions:** shown on every launch. Long and unhinged. The Agree
   button stays disabled until you scroll to the bottom. "I do not agree" asks
   "are you sure?" a few times, then counts as agreeing anyway.
   Then a **reading quiz**: three random questions from `notcrypto/quiz.py`, all answered in the
   terms. Miss any and you're back at the top of the terms, with different questions next time. It
   never says which one you missed. Ctrl+D skips it with the master key: this computer's, or the
   one on the locked file you opened.
3. **"Downloading game packs…":** a fake, purely cosmetic progress screen with
   silly pack names that stalls at 99% for a few seconds.
4. **Lock flow:** pick a file. The machine is set up randomly, the file is run
   through it, and `<name>.annoyed` is written next to the original, which is
   left untouched. The screen shows the "daily key sheet" it used, for flavor.
5. **Unlock flow:** pick a `.annoyed` file. Then you play all six games in random order.
   Beating the fifth runs the file back through the machine and writes the
   original. If that name is already taken, it uses `name (unlocked).ext`.

## Games (all six, every time)
Every game is a real test with no auto-pass and no mercy. **Failing a game
sends you back one game**, or to the first game's restart if you're on game one.

1. **Safe Cracker:** a big combination dial. Three random numbers 0–99, turned
   right, left, right; drag the dial or nudge it one notch with ← →. Landing on the
   number you're after plays a soft click and wobbles the dial (so it works muted).
   Reverse right there to lock it in. Going one notch past it, or reversing anywhere
   else, slips you back to the first number with the same combination. Timer 90 s;
   running out fails, and the next try gets a new combination. It's the only game with a clock.

2. **Color by Number:** a roughly 40×20 grid of numbered cells with a palette of
   about 10 colors. Pick a color, then click or drag to paint. Several colors are
   near-identical shades (three pinks, two teals). No timer; you only win
   if every cell is correct when you press "Done." Five pictures (smug mascot, padlock with a face, TOP SECRET floppy,
   safe door, ghost with a key); each run picks one.

3. **On-Screen Piano:** an on-screen piano "launches" (with a fake boot-up
   animation), and computer keys play notes with real sound (A=C, W=C♯, S=D…).
   You must play a melody in the right order. Melodies are public-domain tunes
   (Beethoven, folk songs, nursery rhymes), picked at random. The only help
   is a cryptic, infuriating hint (plus a mercy sheet listing every tune's keys), such as *"What the deaf man wrote for joy, but only the
   part everyone hums."* A wrong note restarts the melody. No timer.
   The notes are recordings of a real Steinway grand. If the computer has
   no audio output, the game still works silently.

4. **Please Wait:** a dial with a needle and "Please wait while we decrypt,"
   counting down from **1:00:00**. Either wait the full hour, or grab the needle
   with the mouse and drag it to FINISH. The needle is heavy: it slips back toward
   the start if you let go or drag too fast.

5. **Minesweeper:** Google's Hard board, **24×20 with 99 mines**, on Google rules:
   the first click always opens a patch, right-click (or Control-click) flags, and
   clicking a number with enough flags digs the rest. Guessing will sometimes be
   needed. Hitting a mine fails.

6. **Lotería:** the traditional 54-card deck with our own hand-drawn-style art, numbers and names in
   capitals, and your 5-high by 4-across tabla. A card is called every 3 s: it flips over, Alex
   says its name out loud, and a riddle line shows underneath. Click it on your tabla before the next call or
   you lose. Any row, column or the four corners wins once you press ¡Lotería!; pressing
   it without a line loses. Three neighbors play too: Mateo (1 board, misses ~40%),
   Don Chuy (2 boards, misses calls while gossiping) and Abuela (3 boards, never misses,
   shouts in 1 s). A neighbor winning just deals a new round. A sharp player wins about
   1 round in 5, so a game is about 5 minutes.

## Music

- Menus, the lobby between games and Please Wait play hold music (Bossa Nova by Joth, CC0).
- Safe Cracker, Color by Number and Minesweeper play a chiptune loop (Flowerbed Fields by Zane
  Little Music, CC0). Safe Cracker turns it down to 15% so the click comes through; the piano
  pauses it so you can hear the notes.
- Lotería plays an original mariachi loop: two trumpets in thirds, violin, guitarrón and vihuela,
  rendered by `scripts/make_music.py` (16 bars of 6/8, a 16-second seamless loop).
- One sound stream mixes music and effects (`notcrypto/audio.py`), so a note never cuts the music
  off. Track switches crossfade and volume changes fade over a quarter second.
- The speaker button in the top-right corner, or M anywhere, mutes everything; saved in `config.json`.
- Sound effects are synthesized in `notcrypto/sounds.py`, 24 in all: buttons, screen changes and
  pop-ups; winning and losing; and Minesweeper, Color by Number, Please Wait and Lotería. Safe
  Cracker and the piano keep only their own sounds. Frequent sounds stay short and quiet, and the
  same one never starts twice within 50 ms, so dragging doesn't buzz.
- The sound follows the computer's output: on a Mac, NC101 checks once a second and moves over when
  headphones connect or disconnect. Elsewhere it reopens its stream if that stops.
- No sound device means silence, never an error.

- The Lotería caller speaks over the music, which dips to a quarter while he talks.

## Just play a minigame

Ctrl+D, outside an unlocking run and once you're past the download, also offers "Just play a
minigame". It needs this computer's master key but no file. You pick any of the six games; winning,
losing or pressing Leave brings you back to the picker. Opening a locked file ends the game.

## Save

A Save button sits beside the sound button for the whole run. It opens a popup that says "No."
Nothing is saved. The game waits behind the popup.

## Look

- A vault door: near-black green, an engraved dial, one frosted panel per screen, pink for the
  main button and butter yellow for clocks and progress. No emoji anywhere.
- Archivo for titles, Instrument Sans for text, Martian Mono for paths and clocks; all bundled.
- Screens cross-fade in 220 ms while the dial turns three notches. With the computer's reduce
  motion setting on, they change instantly.
- Text is never smaller than 14 px, and every screen has to fit at 900×680.

## Scrambler: byte-level Enigma
A real Enigma design, widened from 26 letters to all 256 byte values:
- A **plugboard** that swaps pairs of byte values.
- **Three rotors** picked from a set of eight fixed wirings (permutations of 0–255),
  each with a ring setting and start position.
- A **reflector**: a fixed pairing with no byte mapped to itself.
- **Stepping** like the original, including the double-step quirk.

Just like the real Enigma, running scrambled bytes through a machine with the same settings
gives back the original, so one function both locks and unlocks. Each file gets
random settings.

## File format (`.annoyed`)
A header (the original filename, the machine settings, and the original's SHA-256), then
the Enigma-scrambled bytes. Unlock checks the hash before writing anything.

- v1 (`NOTCRYPTO1`): the header is one plain JSON line. Still readable.
- v2 (`NOTCRYPTO2`, v2.0.2): a 4-byte header length, then the header scrambled with a
  fixed Enigma setting built into the app, so peeking shows no name or key. Still readable.
- v3 (`NOTCRYPTO3`, written since v2.0.3): a short plain-text note saying where to download
  NC101, a `---` line, then the same body as v2.

## Terminal size
The 31×31 minesweeper board needs about 100×45 characters. If the window is
smaller, the app asks you to enlarge it (in character, of course).

## Left to the builder
Exact wording, colors, art, timer lengths, and code layout. Tests cover the Enigma
round trip and the file format, plus each game's win/lose logic through
Textual's test pilot.
