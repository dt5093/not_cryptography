"""NC101's one window: a stack of pages, the five-game run, and the secret Ctrl+D."""

from __future__ import annotations

import random
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QWidget

from notcrypto.fileformat import unlock_with_master
from notcrypto.ui.dialogs import MasterKeyDialog, ask_decrypt
from notcrypto.ui.gauntlet import GauntletPage
from notcrypto.ui.pages import DownloadPage, HomePage, LockPage, TermsPage, UnlockPage
from notcrypto.ui.worker import run_in_thread

ICON = Path(__file__).resolve().parents[2] / "assets" / "icon.png"
DEFAULT_SIZE = (1100, 800)
MIN_SIZE = (900, 680)


def icon_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", ICON.parents[1]))
    return base / "assets" / "icon.png"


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

        self.show_page("terms")

    # Pages ------------------------------------------------------------------
    def page(self, name: str) -> QWidget:
        return self._pages[name]

    def show_page(self, name: str) -> None:
        self.stack.setCurrentWidget(self._pages[name])

    def _after_terms(self) -> None:
        self.show_page("download")
        self.page("download").start()

    def _after_download(self) -> None:
        self.ready = True
        path, self.pending_path = self.pending_path, None
        if path is not None:
            self._start_gauntlet(path)
        else:
            self.show_page("home")

    # Unlocking --------------------------------------------------------------
    def _start_gauntlet(self, path: Path) -> None:
        self.show_page("gauntlet")
        self.page("gauntlet").start(path)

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
            self._start_gauntlet(path)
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
        in_games = game is not None
        dialog = MasterKeyDialog(self, gauntlet.path if in_games else None, in_games)
        self.master_dialog = dialog
        if game is not None:
            game.paused = True
        dialog.finished.connect(lambda _r: self._dialog_closed(game))
        dialog.chosen.connect(lambda choice, path, key: self._master_chosen(dialog, game, choice,
                                                                            path, key))
        dialog.open()

    def _dialog_closed(self, game) -> None:
        if game is not None and game is self.page("gauntlet").current_game:
            game.paused = False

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
            if game is not None and gauntlet.running and gauntlet.path == path:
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
