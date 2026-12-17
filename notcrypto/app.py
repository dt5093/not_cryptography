"""Start NC101: handle the command-line flags, then open the window."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from notcrypto import desktop, integration
from notcrypto.desktop import clean_path
from notcrypto.fileformat import EXTENSION, lock_in_place
from notcrypto.launcher import self_test
from notcrypto.masterkey import load_fingerprint
from notcrypto.ui import dialogs
from notcrypto.ui import window as window_mod
from notcrypto.ui.theme import apply_theme, icon_path

# On a Mac, files from Open With / the Dock icon arrive just after launch. Wait this long
# before deciding whether NC101 was only opened to lock files (then: lock, quit, no window).
LAUNCH_GRACE_MS = 400


class FileOpenRouter(QObject):
    """macOS hands files to a running app as FileOpen events (double-click, drop on the icon).
    They can arrive before the window exists, so they wait in a queue until attach()."""

    def __init__(self) -> None:
        super().__init__()
        self.window = None
        self.pending_files: list[Path] = []
        self.locked_any = False

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.FileOpen:
            self.handle_file_open(Path(event.file()))
            return True
        return False

    def handle_file_open(self, path: Path) -> None:
        if path.suffix != EXTENSION:
            self.locked_any = True
            lock_files([path])
        elif self.window is None:
            self.pending_files.append(path)
        else:
            self.window.open_locked_file(path, ask=True)

    def attach(self, window) -> None:
        self.window = window
        pending, self.pending_files = self.pending_files, []
        for path in pending:
            self.handle_file_open(path)


def lock_files(paths: list[Path]) -> int:
    master = load_fingerprint()
    locked, failed = [], []
    for p in paths:
        try:
            locked.append(lock_in_place(p, master=master))
        except Exception as e:  # report every file, keep going
            failed.append(f"{p.name}: {e}")
    if failed:
        desktop.notify("NC101 couldn't lock everything", "\n".join(failed), error=True)
        return 1
    what = locked[0].name if len(locked) == 1 else f"{len(locked)} files"
    desktop.notify("Locked with NC101 🔒", f"Encrypted {what}. Good luck to whoever opens it.")
    return 0


def make_app() -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("NC101")
    app.setWindowIcon(QIcon(str(icon_path())))
    apply_theme(app)
    return app


def run_event_loop(app: QApplication) -> int:
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Not-Cryptography 101: lock files with misery.")
    parser.add_argument("file", nargs="?", help="an .annoyed file to unlock")
    parser.add_argument("--self-test", action="store_true", help="check the install and exit")
    parser.add_argument("--lock-in-place", nargs="+", metavar="FILE",
                        help="instantly replace files with locked .annoyed versions")
    parser.add_argument("--open", metavar="FILE",
                        help="ask whether to de-encrypt an .annoyed file (double-click handler)")
    parser.add_argument("--install-integration", action="store_true",
                        help="add the right-click menu and .annoyed file association")
    parser.add_argument("--terminal", action="store_true", help=argparse.SUPPRESS)  # old v1 launcher
    args, _qt_args = parser.parse_known_args(argv)

    if args.self_test:
        return self_test()
    if args.install_integration:
        print(integration.install())
        return 0
    integration.ensure_installed()  # first run from a new location: add right-click + double-click
    if args.lock_in_place:
        return lock_files([clean_path(f) for f in args.lock_in_place])

    app = make_app()
    router = FileOpenRouter()
    app.installEventFilter(router)
    start: Path | None = None
    if args.open:
        start = clean_path(args.open)
        if not dialogs.ask_decrypt(None, start.name):
            return 0
    elif args.file:
        start = clean_path(args.file)

    def show_window() -> None:
        window = window_mod.MainWindow(start_path=start)
        router.attach(window)
        window.show()

    def after_grace() -> None:
        if router.locked_any and not router.pending_files:
            app.quit()  # only opened to lock files: done, no T&C
        else:
            show_window()

    if sys.platform == "darwin" and start is None:
        QTimer.singleShot(LAUNCH_GRACE_MS, after_grace)
    else:
        show_window()
    return run_event_loop(app)
