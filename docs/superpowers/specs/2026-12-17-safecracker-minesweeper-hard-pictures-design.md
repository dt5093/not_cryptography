# Safe Cracker, Minesweeper Hard, more Color by Number pictures — design

Date: 2026-12-17. Approved in conversation ("Looks right").

## Why

- Runaway Button "just isn't fun": it's pure twitch reflex, unlike the other games, which make
  you think or grind. It's replaced by a safe-cracking game the owner asked for.
- Minesweeper should be harder: Google's Hard mode.
- Color by Number gets stale with one picture.

Every game stays beatable, just hard (owner's rule). Only the replacement for Runaway has a clock.

## Approaches

- **Chosen: replace in place.** Safe Cracker takes Runaway's slot in the five-game lineup and
  Runaway's code is removed; Minesweeper changes its size and mine count; extra pictures are
  hand-drawn number grids next to the current one, one picked at random per run.
- Rejected: keep Runaway as an optional sixth game (owner wants it gone).
- Rejected: generate pictures from image files (hand-drawn grids let us place the
  near-identical shades deliberately).
- Rejected (for the safe): a Mastermind-style keypad. Owner picked "crack it by feel".

## Safe Cracker (game id `safecracker`, replaces `runaway`)

- Combination: three numbers 0–99, random per attempt, entered Right, Left, Right.
- A big dial; drag to turn (fast, risky), or ← → for exactly one notch.
- Tell: when the dial lands on the correct number for the current step, a soft click plays
  (generated tone, like the piano) and the dial wobbles visibly, so it works muted.
- Lock in a number by reversing direction while on it; progress shows as ● ○ ○.
- Turning one notch past the correct number (in the current step's direction) = slip:
  the dial resets to step 1, **same combination**, with a message.
- Reversing on a wrong number is also a slip (same reset, same combination). *(My call:
  reversing early is the same mistake as overshooting.)*
- Clock: **90 seconds**. Time out = a loss (back one game, like any loss); the next attempt
  gets a **new combination**.
- After the third number is locked in, the safe opens: win.
- Ctrl+D master key, pause while the box is open, Skip level: same as every game.

## Minesweeper

- Google Hard: 24×20 board, 99 mines. Same Google rules (safe opening first click,
  right/Ctrl-click flags, chording). Must fit at the 900×680 minimum window.

## Color by Number

- Five pictures, each 40×20 using the existing 10-color palette; one picked at random:
  1. Smug mascot (existing)
  2. Padlock with a face (butter lock, smirk in the keyhole; teals for the shine)
  3. Floppy disk with a "TOP SECRET" label (lavender next to its evil twin)
  4. Safe door with a big dial (night with dark details)
  5. Little ghost holding a key over a starry sky (white ghost on lavender clouds)
- Every picture uses near-identical shades side by side. Exact art is the builder's call.

## Non-goals

- No change to the file format, master key, gauntlet rules or other games.

## Left to the builder

Dial look and size, click sound, wobble animation, exact messages, the drawings themselves,
how drag maps to notches.
