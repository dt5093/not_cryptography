# Not-Cryptography 101 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Textual terminal app that "locks" files with a byte-level Enigma machine and makes the recipient beat five hard mini-games to unlock them.

**Architecture:** Pure-Python core (`enigma.py`, `fileformat.py`, `gauntlet.py`, and one model class per game) that is fully unit-tested without a UI. Each game is also a Textual `Screen[bool]` that wraps its model and dismisses with `True` (won) or `False` (failed). The app shell runs Home → T&C → fake download → Lock or Unlock, and the Unlock flow drives a `Gauntlet` that pushes game screens.

**Tech Stack:** Python ≥ 3.10, Textual, numpy + sounddevice (piano tones), pytest + pytest-asyncio (Textual pilot tests).

**Spec:** `docs/design.md`

## Global Constraints

- Entry point: `python notcrypto.py [path/to/file.annoyed]`.
- Locked files use the extension `.annoyed`; header magic is `NOTCRYPTO1`.
- Locking never modifies or deletes the original. Unlocking never overwrites: collisions become `name (unlocked).ext`, then `name (unlocked 2).ext`, and so on.
- Unlock verifies SHA-256 before writing anything.
- Always exactly 5 games per unlock, in random order: runaway, colorbynumber, piano, pleasewait, minesweeper.
- No auto-pass, no difficulty decay, no pity mechanics. Failing → back one game (game 1 restarts itself).
- T&C and fake download run on **every** launch.
- Minesweeper: 31×31, 198 mines. Please Wait: 3600 s. Runaway button never slows.
- Piano melodies are public-domain only.
- Minimum terminal size: 100×45.
- Dependencies: `textual`, `numpy`, `sounddevice` (runtime); `pytest`, `pytest-asyncio` (dev).

## Review Focus

1. **Large files (e.g. a 50 MB video):** a per-byte Python Enigma is slow. Expected: the UI stays responsive (scramble runs in a worker thread) and 1 MB round-trips in under 5 s. Covered in Task 1.
2. **Unlocking garbage** (a non-`.annoyed` file, truncated or tampered file): expected: a friendly error, and nothing is written. Covered in Task 2.
3. **Hostile or odd filenames in the header** (`../../x`, absolute paths): expected: only the basename is used, written next to the `.annoyed`. Covered in Task 2.
4. **Empty (0-byte) files:** expected: a clean round trip. Covered in Task 2.
5. **No audio device / sounddevice import fails:** expected: the piano plays silently and never crashes. Covered in Task 6.
6. **Terminal too small:** expected: a "please enlarge" screen, not a broken board. Covered in Task 9.

---

## File Structure

```
notcrypto.py                     entry point → notcrypto.app.main()
requirements.txt
README.md
notcrypto/__init__.py
notcrypto/enigma.py              byte Enigma: settings, scramble
notcrypto/fileformat.py          .annoyed read/write, lock_file, unlock_file
notcrypto/gauntlet.py            game order + win/fail progression
notcrypto/audio.py               best-effort tone playback
notcrypto/app.py                 App, Home/Terms/Download/Lock/Unlock/Gauntlet/TooSmall screens
notcrypto/terms.py               T&C copy + fake pack names
notcrypto/games/__init__.py      GAME_SCREENS registry
notcrypto/games/base.py          GameScreen base (countdown timer, win/fail)
notcrypto/games/runaway.py
notcrypto/games/colorbynumber.py
notcrypto/games/piano.py
notcrypto/games/pleasewait.py
notcrypto/games/minesweeper.py
tests/test_*.py
```

---

### Task 1: Scaffolding + byte-level Enigma

**Files:**
- Create: `requirements.txt`, `notcrypto/__init__.py`, `notcrypto/enigma.py`, `tests/test_enigma.py`, `pytest.ini` (`asyncio_mode = auto`)

**Interfaces:**
- Produces:
  - `ROTOR_WIRINGS: list[list[int]]`: 8 permutations of `range(256)`, generated once from `random.Random(1918)` (fixed, so every install matches).
  - `NOTCHES: list[int]`: one notch position per rotor, also from that RNG.
  - `REFLECTOR: list[int]`: involution over 0–255 with no fixed points (shuffle 0–255 with `random.Random(1926)`, pair consecutive items).
  - `@dataclass(frozen=True) EnigmaSettings(rotors: tuple[int,int,int], rings: tuple[int,int,int], positions: tuple[int,int,int], plugboard: tuple[tuple[int,int], ...])` with `to_dict() -> dict` / `from_dict(d) -> EnigmaSettings`.
  - `random_settings(rng: random.Random) -> EnigmaSettings`: 3 distinct rotors, random rings/positions, 64 disjoint plug pairs.
  - `scramble(data: bytes, settings: EnigmaSettings) -> bytes`: self-inverse.

- [ ] **Step 1:** `git init`. Write `requirements.txt` (`textual`, `numpy`, `sounddevice`, `pytest`, `pytest-asyncio`), make a `.venv`, `pip install -r requirements.txt`.
- [ ] **Step 2: Write failing tests** in `tests/test_enigma.py`:
  - `test_round_trip`: for 20 random seeds, `scramble(scramble(d, s), s) == d` where `d = os.urandom(5000)`.
  - `test_no_byte_maps_to_itself`: `scramble(bytes([b]*1000), s)` contains no byte `b` (Enigma property).
  - `test_actually_scrambles`: output ≠ input for `b"hello world" * 100`, and the same plaintext byte repeated gives > 50 distinct output bytes (rotors step).
  - `test_reflector_is_involution`: `REFLECTOR[REFLECTOR[i]] == i` and `REFLECTOR[i] != i` for all i.
  - `test_settings_dict_round_trip`.
  - `test_one_megabyte_under_5s`: 1 MiB round trip under 5 s total.
- [ ] **Step 3:** `pytest tests/test_enigma.py`. Expected: FAIL (import error).
- [ ] **Step 4: Implement `notcrypto/enigma.py`.** Classic signal path per byte: step rotors first (right rotor always; middle when the right is at its notch; double-step: if the middle is at its notch, middle and left both step), then plugboard → R → M → L → reflector → L⁻¹ → M⁻¹ → R⁻¹ → plugboard. Rotor forward: `(wiring[(c + pos - ring) % 256] - pos + ring) % 256`; inverse uses precomputed inverse tables. Use local-variable-bound lists in the hot loop to reach the 1 MiB / 5 s target.
- [ ] **Step 5:** `pytest tests/test_enigma.py`. Expected: PASS.
- [ ] **Step 6:** Commit `"add byte-level enigma"`.

### Task 2: `.annoyed` file format

**Files:**
- Create: `notcrypto/fileformat.py`, `tests/test_fileformat.py`

**Interfaces:**
- Consumes: `EnigmaSettings`, `random_settings`, `scramble` (Task 1).
- Produces:
  - `MAGIC = b"NOTCRYPTO1\n"`, `EXTENSION = ".annoyed"`
  - `class CorruptFileError(Exception)`
  - `@dataclass LockedFile(original_name: str, settings: EnigmaSettings, sha256: str, payload: bytes)`
  - `lock_file(src: Path, rng: random.Random | None = None) -> tuple[Path, EnigmaSettings]`: writes `src.name + ".annoyed"` beside src (via `unique_path` if taken).
  - `read_annoyed(path: Path) -> LockedFile`: raises `CorruptFileError` on bad magic or a bad header.
  - `unlock_file(path: Path) -> Path`: descrambles, verifies hash, writes to `unique_path(path.parent / Path(original_name).name)`, and returns that path.
  - `unique_path(p: Path) -> Path`

Layout: `MAGIC` + one line of JSON (`name`, `settings`, `sha256`, `size`) + `\n` + scrambled bytes.

- [ ] **Step 1: Write failing tests:**
  - `test_round_trip_identical`: lock a 10 KB random file, unlock it, and the bytes are equal; the original is unchanged on disk.
  - `test_empty_file_round_trip`.
  - `test_unlock_never_overwrites`: the original still exists → output is `name (unlocked).ext`; a second unlock → `name (unlocked 2).ext`.
  - `test_locked_file_does_not_contain_plaintext`: a file of `b"SECRET"*500` locks to bytes without `b"SECRET"`.
  - `test_bad_magic_raises`, `test_truncated_raises` (cut the payload in half → `CorruptFileError`, and no output file created), `test_tampered_payload_raises` (flip one byte → `CorruptFileError`, nothing written).
  - `test_header_path_traversal_sanitized`: hand-craft a header with name `"../../evil.txt"` → output lands in `path.parent` as `evil.txt`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `fileformat.py`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit `"add .annoyed file format"`.

### Task 3: Gauntlet progression

**Files:**
- Create: `notcrypto/gauntlet.py`, `tests/test_gauntlet.py`

**Interfaces:**
- Produces:
  - `GAME_IDS = ("runaway", "colorbynumber", "piano", "pleasewait", "minesweeper")`
  - `class Gauntlet(order: list[str])` with `.index: int`, `.current -> str`, `.win() -> None`, `.fail() -> None`, `.done -> bool`, `.progress -> tuple[int, int]` (1-based current, 5).
  - `new_gauntlet(rng: random.Random) -> Gauntlet`: a shuffled permutation of `GAME_IDS`.

- [ ] **Step 1: Write failing tests:** `test_always_five_unique_games`; `test_win_advances`; `test_fail_goes_back_one` (index 3 → fail → 2); `test_fail_on_first_stays_first`; `test_done_after_five_wins`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add gauntlet"`.

### Task 4: Game base + Runaway Button

**Files:**
- Create: `notcrypto/games/__init__.py`, `notcrypto/games/base.py`, `notcrypto/games/runaway.py`, `tests/test_runaway.py`

**Interfaces:**
- Produces:
  - `class GameScreen(Screen[bool])`: class attributes `TITLE: str`, `TIME_LIMIT: float | None`. Shows a header with the title and a countdown. On timeout → `self.dismiss(False)`. Helper methods `win()` / `lose()` dismiss once (guard against double dismiss). Subclasses implement `compose_game()`.
  - `GAME_SCREENS: dict[str, type[GameScreen]]` in `games/__init__.py`, keyed by `GAME_IDS` (each later task adds its entry).
  - `RunawayModel(arena_w: int, arena_h: int, btn_w: int = 12, btn_h: int = 3, rng: random.Random)`, `.x, .y`, `FLEE_RADIUS = 3`, `.near(mx, my) -> bool`, `.flee() -> None` (new random position whose rect is not within FLEE_RADIUS of the old one), `.hit(mx, my) -> bool`.
  - `RunawayScreen(GameScreen)`, `TIME_LIMIT = 30`. On `MouseMove` near the button → flee. On click inside the button → win.

- [ ] **Step 1: Write failing tests:**
  - Model: `test_flee_moves_out_of_radius`; `test_stays_in_arena` (1000 flees); `test_no_slowdown` (100 flees in a row are all real moves: position changes every time); `test_hit_detection`.
  - Pilot: `test_timeout_fails`: set `TIME_LIMIT` to 0.2 on a subclass, and the dismiss result is `False`. `test_click_button_wins`: call `pilot.click` on the button's position without a prior hover → `True`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add game base and runaway button"`.

### Task 5: Color by Number

**Files:**
- Create: `notcrypto/games/colorbynumber.py`, `tests/test_colorbynumber.py`

**Interfaces:**
- Consumes: `GameScreen` (Task 4).
- Produces:
  - `PALETTE: list[str]`: 10 hex colors, including 3 near-identical pinks (e.g. `#ff8fb1`, `#ff93b4`, `#fc8daf`) and 2 near-identical teals.
  - `TARGET: list[list[int]]`: 20 rows × 40 cols of palette indices, decoded from an ASCII-art map (one char per color) that draws the mascot being smug.
  - `ColorByNumberModel(target)`, `.paint(x, y, color) -> None`, `.is_complete() -> bool` (every cell equals target), `.wrong_count() -> int`.
  - `ColorByNumberScreen(GameScreen)`, `TIME_LIMIT = 240`. Grid cells show their number; click or drag paints the selected color; palette swatches are selectable with a click or keys 0–9. **Done** → win if complete, otherwise lose.

- [ ] **Step 1: Write failing tests:** `test_target_dimensions` (20×40, all indices < 10); `test_complete_only_when_all_correct`; `test_one_wrong_cell_not_complete`; `test_palette_has_near_identical_shades` (≥ 3 pairs with RGB distance < 12). Pilot: `test_done_with_blank_grid_loses`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add color by number"`.

### Task 6: On-Screen Piano + audio

**Files:**
- Create: `notcrypto/audio.py`, `notcrypto/games/piano.py`, `tests/test_piano.py`

**Interfaces:**
- Consumes: `GameScreen`.
- Produces:
  - `audio.play_tone(freq: float, duration: float = 0.3) -> None`: generate a sine wave with numpy (with a short fade in and out) and play it via sounddevice without blocking. **Any** exception (import, device) is swallowed and audio stays disabled after that.
  - `KEYMAP: dict[str, str]`: `a C4, w C#4, s D4, e D#4, d E4, f F4, t F#4, g G4, y G#4, h A4, u A#4, j B4, k C5, o C#5, l D5, p D#5, ; E5`.
  - `note_freq(note: str) -> float` (A4 = 440).
  - `@dataclass Melody(name: str, notes: list[str], hint: str)` and `MELODIES: list[Melody]`, all public domain: Ode to Joy (`E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 E4 D4 D4`), Twinkle Twinkle (`C4 C4 G4 G4 A4 A4 G4`), Mary Had a Little Lamb (`E4 D4 C4 D4 E4 E4 E4`), Frère Jacques (`C4 D4 E4 C4 C4 D4 E4 C4`), Jingle Bells (`E4 E4 E4 E4 E4 E4 E4 G4 C4 D4 E4`). Each gets a cryptic, infuriating hint that doesn't name the tune or composer outright.
  - `PianoModel(melody)`, `.press(note) -> Literal["ok", "wrong", "done"]`. A wrong note resets progress to 0.
  - `PianoScreen(GameScreen)`, `TIME_LIMIT = 180`. A fake "launching keyboard…" boot animation (~2 s), then an ASCII piano that highlights the pressed key, shows the hint and progress dots, and plays the tone.

- [ ] **Step 1: Write failing tests:** `test_correct_sequence_done`; `test_wrong_note_resets`; `test_note_freq_a4_440` and `C5 ≈ 523.25`; `test_all_melody_notes_playable` (every note is in `KEYMAP.values()`); `test_play_tone_never_raises` (monkeypatch `sounddevice.play` to raise, and also simulate an `ImportError` → no exception).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add piano game"`.

### Task 7: Please Wait

**Files:**
- Create: `notcrypto/games/pleasewait.py`, `tests/test_pleasewait.py`

**Interfaces:**
- Consumes: `GameScreen`.
- Produces:
  - `NeedleModel(total: float = 3600, max_drag_speed: float = 0.08, slip_rate: float = 0.25)`. All positions are fractions from 0 to 1.
    - `.tick(dt)`: elapsed += dt. If not held, `pos` slides toward `elapsed/total` at `slip_rate` per second (never below it).
    - `.grab()`, `.release()`
    - `.drag_to(frac, dt)`: if `(frac - pos) / dt > max_drag_speed`, slip: release the grip and drop `pos` by 0.1 (never below the time floor). Otherwise `pos = frac`.
    - `.finished -> bool` (pos ≥ 1).
  - `PleaseWaitScreen(GameScreen)`, `TIME_LIMIT = None`. An ASCII dial with the needle, "Please wait while we decrypt", and a countdown from `1:00:00`. Mouse down on the needle grabs, drag maps x to a fraction, and mouse up releases. Win when finished.

- [ ] **Step 1: Write failing tests:** `test_waiting_full_hour_finishes` (tick 3600); `test_slow_drag_finishes` (steps of 0.05 every 1 s); `test_fast_drag_slips`; `test_release_slips_back_to_floor`; `test_never_below_time_floor`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add please wait"`.

### Task 8: Minesweeper

**Files:**
- Create: `notcrypto/games/minesweeper.py`, `tests/test_minesweeper.py`

**Interfaces:**
- Consumes: `GameScreen`.
- Produces:
  - `MinesweeperModel(w: int = 31, h: int = 31, mines: int = 198, rng: random.Random)`. Mines are placed on the first reveal, excluding that cell.
    - `.reveal(x, y) -> Literal["ok", "boom", "won"]`: zeros flood-fill.
    - `.toggle_flag(x, y)`, `.cell(x, y) -> CellView` (hidden/flag/number/mine).
    - `.won -> bool` (all non-mine cells revealed).
  - `MinesweeperScreen(GameScreen)`, `TIME_LIMIT = None`. Each cell is 3 chars wide with classic number colors. Left-click reveals and right-click flags. Boom → show the mines for 2 s, then lose.

- [ ] **Step 1: Write failing tests:** `test_exactly_198_mines_and_density` (`198/961` rounds to 0.206); `test_first_click_safe` (200 seeds); `test_flood_fill`; `test_boom`; `test_win_when_all_safe_revealed`; `test_flag_blocks_reveal`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add minesweeper"`.

### Task 9: App shell, flows, entry point

**Files:**
- Create: `notcrypto/terms.py`, `notcrypto/app.py`, `notcrypto.py`, `tests/test_app.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `terms.TERMS_TEXT: str` (long and unhinged, ≥ 40 numbered clauses), `terms.PACK_NAMES: list[str]`.
  - `NotCryptoApp(start_path: Path | None = None, rng: random.Random | None = None, fast: bool = False)`. `fast` shortens the animations for tests.
  - Screens: `HomeScreen` (ASCII banner "Welcome to Not-Cryptography 101!", mascot, pastel CSS, buttons Lock / Unlock / Quit). `TermsScreen` (scrollable; **Agree** disabled until scrolled to the bottom; **I do not agree** asks "Are you sure?" 3 times, then proceeds as agreed). `DownloadScreen` (fake per-pack progress bars, stalls at 99% for ~4 s). `LockScreen` (path `Input`, locks in a worker thread, shows the key sheet). `UnlockScreen` (path `Input` → `read_annoyed` validation, errors shown inline). `GauntletScreen` (shows "Game n/5", pushes `GAME_SCREENS[g.current]`, and handles the result via `win`/`fail`; when done, calls `unlock_file` in a worker and shows the output path). `TooSmallScreen` (shown whenever the size is < 100×45, in character; it disappears on resize).
  - Launch order: T&C → Download → Home. If `start_path` is given, Home goes straight to `UnlockScreen` prefilled.
  - `main()`: parse an optional path argument and run the app. `notcrypto.py` calls `main()`.

- [ ] **Step 1: Write failing pilot tests:** `test_launch_shows_terms_first`; `test_agree_disabled_until_scrolled`; `test_disagree_three_times_proceeds`; `test_lock_flow_writes_annoyed` (tmp file, `fast=True`); `test_unlock_bad_file_shows_error`; `test_gauntlet_win_all_writes_file` (monkeypatch `GAME_SCREENS` with stub screens that dismiss `True` → output file identical to the original); `test_gauntlet_fail_goes_back` (a stub sequence win, win, fail → the progress label shows game 2/5); `test_too_small_screen` (`app.run_test(size=(80, 24))` → `TooSmallScreen` visible).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS. **Step 5:** Commit `"add app shell and flows"`.

### Task 10: README + full verification

**Files:**
- Create: `README.md` (what it is, install steps, `python notcrypto.py`, the fact that the scrambling is not security, and the 100×45 terminal requirement)

- [ ] **Step 1:** Write the README.
- [ ] **Step 2:** `pytest`. Expected: all pass.
- [ ] **Step 3:** Manual smoke run: lock a sample file, launch the unlock, and visually check each game screen renders at 100×45.
- [ ] **Step 4:** Commit `"add readme"`.
