"""NC101's one window: a stack of pages, the six-game run, and the secret Ctrl+D."""

from __future__ import annotations

import random
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QStackedWidget, QWidget

from notcrypto import audio
from notcrypto.fileformat import unlock_with_master
from notcrypto.ui.dialogs import MasterKeyDialog, ask_decrypt
from notcrypto.ui.gauntlet import GauntletPage
from notcrypto.ui.pages import DownloadPage, HomePage, LockPage, TermsPage, UnlockPage
from notcrypto.ui.theme import icon_path
from notcrypto.ui.worker import run_in_thread

DEFAULT_SIZE = (1100, 800)
MIN_SIZE = (900, 680)


class MainWindow(QMainWindow):
    def __init__(self, start_path: Path | None = None, rng: random.Random | None = None,
                 fast: bool = False) -> None:
        super().__init__()
        self.setWindowTitle("NC101")
        self.setWindowIcon(QIcon(str(icon_path())))
        self.setMinimumSize(*MIN_SIZE)
        self.resize(*DEFAULT_SIZE)
        self.pending_path = start_path
        self.ready = False
        self.master_dialog: MasterKeyDialog | None = None

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self._pages: dict[str, QWidget] = {
            "terms": TermsPage(),
            "download": DownloadPage(fast),
            "home": HomePage(),
            "lock": LockPage(),
            "unlock": UnlockPage(),
            "gauntlet": GauntletPage(rng or random.Random(), fast),
        }
        for page in self._pages.values():
            self.stack.addWidget(page)

        terms, download, home = self.page("terms"), self.page("download"), self.page("home")
        terms.accepted.connect(self._after_terms)
        download.done.connect(self._after_download)
        home.lock_clicked.connect(lambda: self.show_page("lock"))
        home.unlock_clicked.connect(lambda: self.show_page("unlock"))
        home.quit_clicked.connect(self.close)
        self.page("lock").back.connect(lambda: self.show_page("home"))
        self.page("unlock").back.connect(lambda: self.show_page("home"))
        self.page("unlock").start_gauntlet.connect(self._start_gauntlet)
        self.page("gauntlet").home.connect(lambda: self.show_page("home"))

        keys = ["Ctrl+D"] + (["Meta+D"] if sys.platform == "darwin" else [])
        self.master_shortcuts: list[QShortcut] = []
        for key in keys:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ApplicationShortcut)
            shortcut.activated.connect(self.open_master_key)
            self.master_shortcuts.append(shortcut)

        # 🔊 in the top-right corner of every page, and M from anywhere in the window.
        self.mute_button = QPushButton(objectName="mute", parent=self.stack)
        self.mute_button.setFocusPolicy(Qt.NoFocus)
        self.mute_button.setFixedSize(42, 34)
        self.mute_button.setToolTip("Mute music and sound (M)")
        self.mute_button.setStyleSheet(
            "QPushButton#mute { background: rgba(30, 27, 46, 140); border: none;"
            " border-radius: 10px; padding: 0; font-size: 18px; }"
            "QPushButton#mute:hover { background: rgba(30, 27, 46, 220); }")
        self.mute_button.clicked.connect(self.toggle_mute)
        self.mute_shortcut = QShortcut(QKeySequence(Qt.Key_M), self)
        self.mute_shortcut.activated.connect(self.toggle_mute)
        audio.restore_mute()
        self._show_mute()

        self.show_page("terms")

    # Sound ------------------------------------------------------------------
    def toggle_mute(self) -> None:
        audio.set_muted(not audio.is_muted())
        self._show_mute()

    def _show_mute(self) -> None:
        self.mute_button.setText("🔇" if audio.is_muted() else "🔊")
        self._place_mute()

    def _place_mute(self) -> None:
        self.mute_button.move(self.stack.width() - self.mute_button.width() - 6, 6)
        self.mute_button.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_mute()

    # Pages ------------------------------------------------------------------
    def page(self, name: str) -> QWidget:
        return self._pages[name]

    def show_page(self, name: str) -> None:
        self.stack.setCurrentWidget(self._pages[name])
        self._place_mute()
        if name != "gauntlet":
            audio.play_music("lobby")
            audio.set_music_level(1.0)

    def _after_terms(self) -> None:
        self.show_page("download")
        self.page("download").start()

    def _after_download(self) -> None:
        self.ready = True
        path, self.pending_path = self.pending_path, None
        if path is not None:
            self._check_then_start(path)
        else:
            self.show_page("home")

    # Unlocking --------------------------------------------------------------
    def _start_gauntlet(self, path: Path) -> None:
        self.show_page("gauntlet")
        self.page("gauntlet").start(path)

    def _check_then_start(self, path: Path) -> None:
        """Read the file's header first, so a broken file fails now, not after six games."""
        self.show_page("unlock")
        self.page("unlock").choose(path)

    def open_locked_file(self, path: Path, ask: bool) -> None:
        """A .annoyed file was double-clicked (or dropped on the app icon)."""
        gauntlet = self.page("gauntlet")
        self.raise_()
        self.activateWindow()
        if gauntlet.running:
            gauntlet.notice(f"Finish unlocking {gauntlet.path.name} first")
            return
        if ask and not ask_decrypt(self, path.name):
            return
        if self.ready:
            self._check_then_start(path)
        else:
            self.pending_path = path

    # Master key -------------------------------------------------------------
    def current_game(self):
        g = self.page("gauntlet")
        return g.current_game if g.running else None

    def open_master_key(self) -> None:
        if self.master_dialog is not None and self.master_dialog.isVisible():
            self.master_dialog.raise_()
            self.master_dialog.activateWindow()
            return
        gauntlet = self.page("gauntlet")
        game = self.current_game()
        in_games = gauntlet.running and not gauntlet.forced
        dialog = MasterKeyDialog(self, gauntlet.path if in_games else None, in_games,
                                 can_skip=game is not None)
        self.master_dialog = dialog
        gauntlet.hold()
        if game is not None:
            game.paused = True
        dialog.finished.connect(lambda _r: self._dialog_closed(game))
        dialog.chosen.connect(lambda choice, path, key: self._master_chosen(dialog, game, choice,
                                                                            path, key))
        dialog.open()

    def _dialog_closed(self, game) -> None:
        gauntlet = self.page("gauntlet")
        if game is not None and game is gauntlet.current_game:
            game.paused = False
        gauntlet.release()

    def _master_chosen(self, dialog: MasterKeyDialog, game, choice: str, path: Path,
                       key: str) -> None:
        gauntlet = self.page("gauntlet")
        if choice == "skip":
            dialog.accept()
            if game is not None and game is gauntlet.current_game:
                gauntlet.skip_level()
            return
        dialog.show_message("Force de-encrypting…")

        def done(out: Path) -> None:
            if gauntlet.running and not gauntlet.forced and gauntlet.path == path:
                dialog.accept()
                gauntlet.force_finish(out)
            else:
                dialog.show_message(f"Unlocked, no games needed. 😎\n{out}")

        def failed(e: Exception) -> None:
            dialog.show_message(f"Couldn't unlock it: {getattr(e, 'strerror', None) or e}")

        run_in_thread(lambda: unlock_with_master(path, key), done, failed)

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
        app = QApplication.instance()
        if app is not None and hasattr(app, "window_closed"):
            app.window_closed(self)
