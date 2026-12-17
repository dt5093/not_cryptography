# NC101 in a real window (Qt) — design

## Intent

NC101 runs inside Terminal today, and the terminal makes it feel janky. Tiles are text characters, so they come out tall and thin. The layout depends on each person's window and font, clicks snap to whole characters, and every launch has to open Terminal first. The De-encrypt crash came from that last step. The owner wants NC101 to open as its own app window, in a **cartoony** style: the same pastel colors and mascot, with rounded buttons and smooth tiles. Nobody uses NC101 yet, so nothing has to stay compatible with old versions, but every feature it has today must survive.

## Goals

- NC101 opens as a normal desktop window on Mac, Windows and Linux. It never opens Terminal.
- Every current feature works the same way:
  - T&C, which must be scrolled to the bottom before Agree unlocks. Disagreeing 3 times proceeds anyway.
  - The fake game-pack download.
  - The home screen with the mascot.
  - Lock (in place) and Unlock.
  - The gauntlet: 5 games in random order; losing sends you back one game.
  - The five games and their rules:
    - Runaway Button: 30 s.
    - Color by Number: 240 s; 10 colors, including near-identical ones.
    - On-screen Piano: 180 s; cryptic hint; one wrong note resets your progress.
    - Please Wait: a 1-hour timer, or drag the slippery needle to the finish.
    - Minesweeper: Google rules, 18×14, 50 mines.
  - The master key (Ctrl+D anywhere → set the key, or Skip level / Force de-encrypt). Game clocks pause while the master key box is open.
  - The right-click "Encrypt with NC101".
  - Double-clicking `.annoyed` → "This file is encrypted with NC101, would you like to de-encrypt now?" → the games.
  - Showing up in Recents, the app icon, and silent mode for tests.
- Lock and Unlock take a file from a **Choose file…** button or **drag-and-drop onto the window**. Typing a path is no longer needed.
- Every game **fills the window and resizes with it**:
  - Minesweeper tiles are true squares.
  - The piano is drawn as a real keyboard that you can click or play with the keyboard.
  - The needle drags smoothly.
  - The runaway button slides away from the mouse.
  - Color by number paints by click or drag.

## Non-goals

- New games or rule changes, apart from what's listed above.
- Code signing and notarization. Friends still see the "unverified app" warnings.
- A single running copy on Windows (opening a second `.annoyed` there may start a second window). Mac does this naturally.
- An Intel Mac build.
- Real MIDI sound. Tones stay as they are (numpy + sounddevice).

## Anti-goals (failure even if it works)

- **It still feels janky:**
  - Blurry or stretched drawing.
  - Layouts that break when the window is resized.
  - Clicks that land on the wrong square.
  - Anything that opens Terminal.
- **The window version loses a feature,** especially the master key, in-place locking with its safety check, or the right-click menu.
- **It looks generic.** A grey default Qt look instead of the NC101 pastel style.

## Constraints

- Python 3.12, **PySide6** (Qt 6), with only QtCore, QtGui and QtWidgets used, to keep downloads smaller.
- Tests run without a screen (`QT_QPA_PLATFORM=offscreen`) on GitHub's Windows, Mac and Linux machines, using **pytest-qt**.
- Packaging stays PyInstaller plus `scripts/build.py` plus the existing GitHub workflow:
  - The Mac build is a real `NC101.app`: PyInstaller `--windowed`, with the binary at `Contents/MacOS/NC101`.
  - Windows is a single `.exe` with no console window.
  - Linux is a single binary in a zip.
- The Mac app must still:
  - own the `.annoyed` type;
  - be ad-hoc signed after its Info.plist is edited;
  - be zipped with `ditto`.
- The master key shortcut:
  - **Windows/Linux:** Ctrl+D.
  - **Mac:** both Control+D and Cmd+D. Qt maps "Ctrl" to Cmd on Mac, and this also honors the owner's original Cmd+Ctrl+D wish.

## Approaches considered

1. **Python + Qt (PySide6), keeping the core.** Chosen. The scrambler, the file format, the master key, Recents, the right-click and double-click setup, the gauntlet order and the rules of every game are already separate from how they're drawn, and are covered by about 80 tests. Only the screens and game drawing get rebuilt.
2. **Java + JavaFX.** Its packaging is nicer, and it has built-in MIDI. It means rewriting and re-testing everything, including the parts that work, for no gain the owner asked for.
3. **Python + pygame.** Great for the games, but clumsy for the T&C, text boxes, file choosers and popups.

The owner chose approach 1 and a cartoony look.

## How it's built (decided)

### What stays as is
These modules are unchanged:
- `enigma.py`, `fileformat.py`, `masterkey.py` and `recents.py`.
- `integration.py`, except the Mac binary path, which changes.
- `gauntlet.py`, `terms.py` and `audio.py`.

The game **models** stay in `notcrypto/games/<game>.py`, with all their Textual code removed:
- `RunawayModel`, `ColorByNumberModel` (plus `PALETTE` and `TARGET`), and `PianoModel` (plus `Melody`, `MELODIES`, `KEYMAP` and `note_freq`).
- `NeedleModel` and `MinesweeperModel`.

Their tests stay too.

### What goes
- Textual and everything built on it:
  - `notcrypto/app.py`'s screens, `TooSmallScreen` and `games/base.py`.
  - `launcher.request_terminal_size`.
  - `desktop.terminal_script`, `open_in_terminal`, `run_here` and `start_unlock`.
  - The AppleScript applet in `build.py`.
- `pytest-asyncio`, if nothing else needs it.

### New UI package `notcrypto/ui/`
- **`theme.py`**:
  - Colors: background `#1e1b2e`, panel `#2a2440`, pink `#f6b8d1`, mint `#7ee0c3`, butter `#ffd166`, lavender `#c9b8f0`, red `#ff4d6d`.
  - One app-wide Qt style sheet: rounded buttons with a pressed look, rounded text boxes, and a pink header bar.
  - A friendly rounded system font.
- **`window.py`**: `MainWindow`, a `QStackedWidget` of pages.
  - Starts at 1100×800, with a minimum of 900×680.
  - Title "NC101", with the app icon.
  - Owns the master key shortcut and the gauntlet.
- **Pages:**
  - `TermsPage`: scrolling text; Agree is disabled until scrolled to the bottom; 3 disagrees proceed.
  - `DownloadPage`: progress bar and pack names; ~10 s, or near-instant in fast mode.
  - `HomePage`: banner, mascot, and Lock / Unlock / Quit buttons.
  - `LockPage` / `UnlockPage`: a drop zone plus Choose file… The lock key sheet is shown after locking.
  - `GauntletPage`: status between games, and the final "UNLOCKED" or "FORCE DE-ENCRYPTED" message with the file's location and a Back to home button.
- **`ui/games/`**:
  - `GameWidget(QWidget)` base class:
    - Pink header with "Game n/5 · Title · ⏱ mm:ss" and an instructions line.
    - `finished = Signal(bool)` fires exactly once.
    - `TIME_LIMIT` countdown, paused while `paused` is true (set by the window while a master key dialog is open).
    - `win()` / `lose()`.
  - One subclass per game. Each one draws itself in `paintEvent` from its model and scales to fit its area:
    - **Minesweeper**:
      - Square tiles in a lavender checkerboard with mint, butter and pink numbers.
      - Left-click digs, right-click flags; on a Mac trackpad, two-finger click or Control-click also flags.
      - A "💣 n left" counter.
      - 2 s pause on boom.
    - **Piano**:
      - 10 white keys and 7 black keys, labelled with their keyboard letters.
      - Pressed keys light up.
      - The boot animation and the hint text are kept.
    - **Please Wait**:
      - A rounded track with a draggable needle and the time remaining.
      - The slip and flash messages are kept.
    - **Runaway**:
      - An arena with the DECRYPT button. The model is driven in its existing grid units: the arena is mapped onto the 80×24 grid.
      - The button glides to its new spot over ~80 ms.
    - **Color by Number**:
      - The 20×40 grid with a number in each cell.
      - Click or drag to paint.
      - Swatches, keys 0–9, and Done.
- **`dialogs.py`**:
  - `MasterKeyDialog`: set the key, or check the file and key; during the games it asks for the key only.
  - `MasterChoiceDialog`: Skip level (disabled outside the games) or Force de-encrypt.
  - `ask_decrypt(parent, name) -> bool`: the de-encrypt popup as a `QMessageBox`.

### Launching (`notcrypto/app.py` → `main(argv)`)
- These flags keep their meaning and need no window:
  - `--self-test`: now also builds every page and game offscreen.
  - `--install-integration`.
  - `--lock-in-place FILE...`: a silent lock plus a notification.
- **No arguments:** open the window on the T&C.
- **`--open FILE`** (the Windows double-click handler): the de-encrypt popup. Yes → the window opens, goes through the T&C and download as usual, then starts the gauntlet on that file. No → exit.
- **`FILE`:** the same as `--open`, but without the popup (used by Linux and tests).
- **Mac:**
  - Finder sends files as "open document" events, which Qt delivers as `QFileOpenEvent`.
  - `.annoyed` → de-encrypt popup → gauntlet.
  - Any other file dropped onto the app icon is locked in place straight away, with a notification, as it is today.
  - PyInstaller's argv emulation stays off.
- The desktop integration is still set up on the first windowed launch from a new location.

### Packaging
- `build.py`:
  - **Mac:** builds `--windowed --onedir --name NC101 --icon icon.icns` → `dist/NC101.app`. Then it adds the `.annoyed` type and bundle id to Info.plist, sets the version, re-signs ad-hoc, runs `--self-test` and zips with `ditto`.
  - **Windows:** `--onefile --windowed --icon icon.ico`.
  - **Linux:** `--onefile --windowed`.
- `integration.install_mac` points the Quick Action at `Contents/MacOS/NC101`.
- The CI workflow adds the Linux libraries Qt needs for offscreen tests and sets `QT_QPA_PLATFORM=offscreen` for tests.

## Left to the builder

- Exact pixel sizes, spacing and font weights within the theme. It should look cartoony, like the icon.
- How each paint routine is organized, and any animation easing.
- Whether the gauntlet "between games" pause stays at 2 s, within 1–2 s.
- How the Linux build pulls in Qt's offscreen and xcb plugins.
