# Safe Cracker, Minesweeper Hard, more pictures — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Runaway with a crack-it-by-feel Safe Cracker, make Minesweeper Google Hard, and give Color by Number five random pictures.

**Architecture:** Each game is a pure model in `notcrypto/games/<id>.py` plus a Qt widget in `notcrypto/ui/games/<id>.py` registered in `GAME_WIDGETS`; the gauntlet picks from `GAME_IDS`. Safe Cracker follows that split exactly; the other two changes stay inside their existing files.

**Tech Stack:** Python 3.12, PySide6 (QtCore/QtGui/QtWidgets only), pytest + pytest-qt (offscreen).

**Spec:** `docs/superpowers/specs/2026-12-17-safecracker-minesweeper-hard-pictures-design.md`

## Global Constraints

- Every game beatable, just hard. Only Safe Cracker has a clock: `TIME_LIMIT = 90`.
- Safe: three numbers 0–99, directions Right, Left, Right; slip = same combination; timeout = loss with a new combination next attempt (a new widget is built per attempt, so a new combo falls out of construction).
- Tell = click sound **and** a visible wobble (must work muted).
- Minesweeper: 24×20, 99 mines, Google rules unchanged; fits a 900×680 window.
- Color by Number: five 40×20 pictures, palette unchanged, one chosen at random.
- Tests run with `QT_QPA_PLATFORM=offscreen NOTCRYPTO_SILENT=1` (conftest sets both). Full suite: `.venv/bin/python -m pytest -q`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A fast drag that jumps several notches in one mouse move must still slip on overshoot (each notch processed). Pinned in Task 4.
2. Dial wrap-around (99→0 turning right, 0→99 turning left) must not break the tell or slips. Pinned in Task 3.
3. The master key pause must stop Safe Cracker's 90 s clock. Pinned in Task 4.
4. Minesweeper Hard at the 900×680 minimum: every tile inside the board widget and ≥ 20 px. Pinned in Task 1.
5. Every picture is a valid 20×40 grid of palette numbers and actually puts a near-identical pair side by side. Pinned in Task 2.

---

### Task 1: Minesweeper Hard

**Files:** Modify `notcrypto/games/minesweeper.py`, `notcrypto/ui/games/minesweeper.py`, `README.md`; Test `tests/test_minesweeper.py`, `tests/ui/test_minesweeper_widget.py`

**Interfaces:** Produces `MinesweeperModel(w=24, h=20, mines=99, rng=None)` (new defaults).

- [ ] **Step 1: Update tests to Hard.** Rename `test_50_mines_on_googles_medium_board` → `test_99_mines_on_googles_hard_board` asserting `(m.w, m.h) == (24, 20)` and 99 mines; change the `% 18`, `% 14`, `== 50`, `mines_left == 50` cases to 24/20/99; widget counter test expects `"99 left"`. Add:

```python
def test_hard_board_fits_minimum_window(qtbot):  # tests/ui/test_minesweeper_widget.py
    w = MinesweeperWidget(progress_label="Game 1/5", rng=random.Random(1))
    qtbot.addWidget(w); w.resize(900, 600); w.show(); qtbot.waitExposed(w)
    b = w.board
    assert b.tile_px() >= 20
    assert b.rect().contains(b.cell_rect(23, 19))
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_minesweeper.py tests/ui/test_minesweeper_widget.py -q` — Expected: FAIL (18×14/50 still).
- [ ] **Step 3: Implement.** Defaults `w=24, h=20, mines=99`; module docstring "24x20 (Google's Hard board) with 99 mines"; `INSTRUCTIONS` says "99 mines"; board `setMinimumSize(24 * 20, 20 * 20)`; README line 11 → "Google rules, 24×20, 99 mines (Google's Hard)".
- [ ] **Step 4: Run** the same command — Expected: PASS. Then full suite.
- [ ] **Step 5: Commit** "Minesweeper: Google Hard (24x20, 99 mines)".

### Task 2: Five Color by Number pictures

**Files:** Modify `notcrypto/games/colorbynumber.py`, `notcrypto/ui/games/colorbynumber.py`; Test `tests/test_colorbynumber.py`, `tests/ui/test_colorbynumber_widget.py`

**Interfaces:** Produces `PICTURES: dict[str, list[list[int]]]` with keys `"mascot", "padlock", "floppy", "safe", "ghost"` (in that order); `TARGET = PICTURES["mascot"]` kept for existing tests; `ColorByNumberWidget(progress_label="", picture: list[list[int]] | None = None, rng: random.Random | None = None, parent=None)` — `picture` wins, else `rng.choice(list(PICTURES.values()))` (`random.Random()` when no rng).

- [ ] **Step 1: Write failing tests** in `tests/test_colorbynumber.py`:

```python
TWINS = {frozenset(p) for p in [(1, 2), (1, 3), (2, 3), (4, 5), (0, 9)]}

def test_five_pictures_all_valid():
    assert list(PICTURES) == ["mascot", "padlock", "floppy", "safe", "ghost"]
    for name, grid in PICTURES.items():
        assert len(grid) == 20 and all(len(r) == 40 for r in grid), name
        assert all(0 <= c < 10 for r in grid for c in r), name

def test_every_picture_puts_twin_shades_side_by_side():
    for name, g in PICTURES.items():
        pairs = {frozenset((g[y][x], g[y][x + 1])) for y in range(20) for x in range(39)}
        pairs |= {frozenset((g[y][x], g[y + 1][x])) for y in range(19) for x in range(40)}
        assert pairs & TWINS, name
```

and in the widget tests: `ColorByNumberWidget(rng=random.Random(s))` for seeds 0..40 produces all five pictures (compare `w.model.target` to `PICTURES` values); and `picture=PICTURES["ghost"]` is used as given. Make `_paint_by_hand`/win tests use `w.model.target` instead of `TARGET`.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_colorbynumber.py tests/ui/test_colorbynumber_widget.py -q` — Expected: FAIL (no `PICTURES`).
- [ ] **Step 3: Implement.** Draw four new 40×20 digit-art grids per the spec's list (padlock with face; floppy disk with "TOP SECRET" label; safe door with dial; ghost holding a key over stars); parse each like `_ART`. Widget picks per the Interfaces line. Drop the old "every color used" assertion only if a new picture can't use all ten (it applies to `TARGET` only; keep it).
- [ ] **Step 4: Run** the same command, then the full suite — Expected: PASS. Render each picture once painted (offscreen grab) and look at it.
- [ ] **Step 5: Commit** "Color by Number: five pictures, one at random".

### Task 3: Safe model

**Files:** Create `notcrypto/games/safecracker.py`; Test `tests/test_safecracker.py`

**Interfaces:** Produces `DIAL = 100`, `DIRECTIONS = (+1, -1, +1)` (Right = +1), and

```python
class SafeModel:
    def __init__(self, rng: random.Random | None = None,
                 combo: tuple[int, int, int] | None = None) -> None: ...
    combo: tuple[int, int, int]; position: int; step: int   # step 0..3; 3 = open
    def turn(self, delta: int) -> str: ...   # delta is +1 or -1 (one notch)
```

`turn` returns exactly one of `"move"`, `"click"`, `"locked"`, `"slip"`, `"open"`. Rules (step `s`, target `t = combo[s]`, direction `d = DIRECTIONS[s]`, `p` = position before the move):
1. `delta == d` and `p == t` → overshoot → **slip**: `position = 0`, `step = 0`, combo unchanged.
2. `delta == -d` and `p == t` → **locked**: `step += 1`; if `step == 3` return **open** (position unchanged); else move `position = (p + delta) % DIAL` and return `"click"` if it now equals `combo[step]`, else `"locked"`.
3. `delta == -d` and `p != t` → **slip** (reversed on a wrong number).
4. Otherwise move `position = (p + delta) % DIAL`; return `"click"` if `position == t`, else `"move"`.
Random combo: first number `rng.randint(1, 99)` (never 0, so the fresh dial isn't already on it); others `rng.randint(0, 99)`. Turning after open returns `"open"` and changes nothing.

- [ ] **Step 1: Write failing tests**: click exactly on landing; overshoot by one = slip with same combo and position 0; reverse on target = locked and step advances; reverse off target = slip; full solve `combo=(5, 90, 10)` by single notches (R to 5, L to 90 wrapping through 0, R to 10, reverse) returns `"open"`; wrap-around click at `combo=(99, 1, 50)` via R through 98→99 and L from 99 → 0 → 99 … to 1; rng combos have first number ≥ 1 and differ for two different seeds.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_safecracker.py -q` — Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `SafeModel` per the rules above.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** "Safe Cracker model".

### Task 4: Safe Cracker widget

**Files:** Create `notcrypto/ui/games/safecracker.py`; Modify `notcrypto/ui/games/__init__.py`; Test `tests/ui/test_safecracker_widget.py`

**Interfaces:** Consumes Task 3. Produces `SafeCrackerWidget(progress_label="", rng=None, parent=None)` with `TITLE = "Safe Cracker"`, `TIME_LIMIT = 90`, attributes `model: SafeModel`, `dial: SafeDial`, `turn(delta: int) -> str` (applies one notch, plays the tell, updates labels, wins on `"open"`); `SafeDial.wobbling: bool` (true while the wobble animation runs); labels `safe-status` (e.g. `"Number 2 of 3: turn LEFT ◂   ● ○ ○"`) and `safe-message` (slip text: "Slipped past it. Back to the first number, same combination."). Registers `GAME_WIDGETS["safecracker"]`.

- [ ] **Step 1: Write failing tests** (widget with `rng=random.Random(4)`, then set `w.model = SafeModel(combo=(5, 90, 10))` and refresh): Right arrow ×5 → last result `"click"` and `w.dial.wobbling`; one more Right → slip message shown, `w.model.step == 0`, combo same; a drag that crosses from 0 to ~8 notches in **one** mouse move ends in a slip (Review Focus 1: the widget turns notch by notch, so the click at 5 is followed by an overshoot); solving by keys emits `finished(True)`; `w.advance(91)` emits `finished(False)`; with `w.paused = True`, `w.advance(200)` emits nothing (Review Focus 3); registered in `GAME_WIDGETS`.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/ui/test_safecracker_widget.py -q` — Expected: FAIL.
- [ ] **Step 3: Implement.** Dial painted in `paintEvent` (big circle, ticks every notch, numbers every 10, pointer at top); drag maps angle change to notches at 3.6° each and calls `turn` once per notch, stopping early on slip; Left/Right keys = −1/+1 (ignore Ctrl/Meta); on `"click"`/`"locked"`: `audio.play_tone(1800, 0.03)` and a ~180 ms `QVariantAnimation` wobble of a few degrees. Instructions: "Find three numbers: RIGHT, LEFT, RIGHT. A click and a wobble mean you're on it — reverse to lock it in. Go one past and you start over. 90 seconds."
- [ ] **Step 4: Run** — Expected: PASS. Screenshot at 900×680 and look: dial and labels fully visible.
- [ ] **Step 5: Commit** "Safe Cracker widget".

### Task 5: Swap Runaway out for Safe Cracker

**Files:** Modify `notcrypto/gauntlet.py`, `notcrypto/ui/art.py`, `notcrypto/ui/games/__init__.py`, `notcrypto/terms.py`, `scripts/screenshots.py`, `tests/ui/test_game_base.py`, `README.md`, `docs/design.md`; Delete `notcrypto/games/runaway.py`, `notcrypto/ui/games/runaway.py`, `tests/test_runaway.py`, `tests/ui/test_runaway_widget.py`

**Interfaces:** `GAME_IDS = ("safecracker", "colorbynumber", "piano", "pleasewait", "minesweeper")`; `GAME_NAMES["safecracker"] = "Safe Cracker"`.

- [ ] **Step 1: Change the test first:** `test_only_runaway_has_a_clock` → `test_only_safecracker_has_a_clock` (`limits.pop("safecracker") == 90`, rest `None`, and `"runaway" not in GAME_WIDGETS`).
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/ui/test_game_base.py -q` — Expected: FAIL.
- [ ] **Step 3: Implement** the swap: the IDs, name, registration (remove Runaway import), delete the four Runaway files, `terms.py` gag `"runaway_button_legs.dll"` → `"safe_stethoscope.dll"`, screenshots `("minesweeper", "safecracker")`, README game 1 → "**Safe Cracker**: turn the dial right, left, right; a click and a wobble mean you're on the number. Go one past and start over. 90 seconds.", design.md game 1 rewritten to the spec's Safe Cracker section. `grep -rni runaway notcrypto tests scripts README.md docs/design.md` → nothing.
- [ ] **Step 4: Run** the full suite and `.venv/bin/python notcrypto.py --self-test` — Expected: PASS and `self-test ok`.
- [ ] **Step 5: Commit** "Replace Runaway with Safe Cracker"; bump `scripts/build.py` `VERSION` to `"2.1"` in the same commit.
