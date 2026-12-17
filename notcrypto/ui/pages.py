"""The window's pages before the games: T&C, the fake download, home, lock and unlock."""

from __future__ import annotations

from pathlib import Path
from time import monotonic

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QPixmap
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QTextBrowser, QVBoxLayout, QWidget)

from notcrypto.fileformat import CorruptFileError, lock_in_place, read_annoyed
from notcrypto.masterkey import load_fingerprint
from notcrypto.terms import DISAGREE_PROMPTS, PACK_NAMES, TERMS_TEXT
from notcrypto.ui.art import FOOTNOTE, MASCOT_SAYS, TAGLINE, WELCOME, key_sheet
from notcrypto.ui.theme import COLORS, icon_path
from notcrypto.ui.worker import run_in_thread

MONO = ["Menlo", "SF Mono", "Consolas", "DejaVu Sans Mono", "monospace"]


def mono_font(px: int) -> QFont:
    f = QFont()
    f.setFamilies(MONO)
    f.setPixelSize(px)
    f.setStyleHint(QFont.Monospace)
    return f


def button(text: str, name: str, kind: str | None = None) -> QPushButton:
    b = QPushButton(text, objectName=name)
    if kind:
        b.setProperty("kind", kind)
    b.setCursor(Qt.PointingHandCursor)
    return b


def title(text: str) -> QLabel:
    t = QLabel(text, alignment=Qt.AlignCenter)
    t.setStyleSheet(f"color: {COLORS['pink']}; font-size: 28px; font-weight: 800;")
    return t


class TermsPage(QWidget):
    accepted = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.disagreements = 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(60, 36, 60, 36)
        lay.addWidget(title("Before we begin, please read and agree to the following."))
        self.text = QTextBrowser()
        self.text.setPlainText(TERMS_TEXT)
        self.text.setStyleSheet(f"padding: 18px; color: {COLORS['lavender']}; font-size: 16px;")
        lay.addWidget(self.text, 1)
        self.nag = QLabel("Scroll to the very bottom to wake up the Agree button.",
                          alignment=Qt.AlignCenter)
        self.nag.setStyleSheet(f"color: {COLORS['butter']};")
        lay.addWidget(self.nag)
        row = QHBoxLayout()
        row.addStretch(1)
        self.agree = button("I agree", "agree")
        self.agree.setEnabled(False)
        self.disagree = button("I do not agree", "disagree", "pink")
        row.addWidget(self.agree)
        row.addSpacing(16)
        row.addWidget(self.disagree)
        row.addStretch(1)
        lay.addLayout(row)
        bar = self.text.verticalScrollBar()
        bar.valueChanged.connect(self._check_scroll)
        bar.rangeChanged.connect(self._check_scroll)
        self.agree.clicked.connect(self.accepted.emit)
        self.disagree.clicked.connect(self._on_disagree)

    def _check_scroll(self, *_args) -> None:
        bar = self.text.verticalScrollBar()
        if self.isVisible() and bar.value() >= bar.maximum():
            self.agree.setEnabled(True)
            self.nag.setText("")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self, self._check_scroll)

    def _on_disagree(self) -> None:
        if self.disagreements < len(DISAGREE_PROMPTS):
            self.disagree.setText(DISAGREE_PROMPTS[self.disagreements])
            self.nag.setText("Hmm. Take a moment to reconsider.")
            self.disagreements += 1
        else:
            self.accepted.emit()


class DownloadPage(QWidget):
    done = Signal()

    def __init__(self, fast: bool = False) -> None:
        super().__init__()
        self.run_s, self.stall_s = (0.3, 0.1) if fast else (6.0, 4.0)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(120, 40, 120, 40)
        lay.addStretch(1)
        lay.addWidget(title("Downloading game packs…"))
        self.bar = QProgressBar(maximum=100, textVisible=False)
        self.bar.setFixedHeight(24)
        lay.addWidget(self.bar)
        self.pack = QLabel(alignment=Qt.AlignCenter)
        self.pack.setStyleSheet(f"color: {COLORS['lavender']};")
        lay.addWidget(self.pack)
        self.log = QLabel(alignment=Qt.AlignHCenter | Qt.AlignTop)
        self.log.setFont(mono_font(14))
        self.log.setStyleSheet(f"color: {COLORS['mint']};")
        self.log.setMinimumHeight(len(PACK_NAMES) * 22)
        lay.addWidget(self.log)
        lay.addStretch(2)
        self._timer = QTimer(self, interval=50)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._t0 = monotonic()
        self._timer.start()
        self._tick()

    def _tick(self) -> None:
        elapsed = monotonic() - self._t0
        progress = min(99.0, elapsed / self.run_s * 99)
        done_packs = min(len(PACK_NAMES), int(progress / 99 * len(PACK_NAMES)))
        self.bar.setValue(int(progress))
        self.log.setText("\n".join(f"✓ {p}" for p in PACK_NAMES[:done_packs]))
        if progress < 99:
            self.pack.setText(f"Fetching {PACK_NAMES[min(done_packs, len(PACK_NAMES) - 1)]}…")
        elif elapsed < self.run_s + self.stall_s:
            self.pack.setText("Finalizing… (this is the slow part) (it's always the slow part)")
        else:
            self._timer.stop()
            self.bar.setValue(100)
            self.done.emit()


class HomePage(QWidget):
    lock_clicked = Signal()
    unlock_clicked = Signal()
    quit_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        welcome = QLabel(WELCOME, alignment=Qt.AlignCenter)
        welcome.setStyleSheet(f"color: {COLORS['pink']}; font-size: 40px; font-weight: 900;")
        lay.addWidget(welcome)
        tagline = QLabel(TAGLINE, alignment=Qt.AlignCenter)
        tagline.setStyleSheet(f"color: {COLORS['lavender']}; font-size: 18px;")
        lay.addWidget(tagline)
        footnote = QLabel(FOOTNOTE, alignment=Qt.AlignCenter)
        footnote.setStyleSheet("color: #8a80a8; font-size: 13px; font-style: italic;")
        lay.addWidget(footnote)
        lay.addSpacing(26)
        friend = QHBoxLayout()
        friend.addStretch(1)
        mascot = QLabel(objectName="mascot")
        mascot.setPixmap(QPixmap(str(icon_path())).scaled(
            150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        friend.addWidget(mascot)
        friend.addSpacing(14)
        bubble = QLabel(f"“{MASCOT_SAYS}”", objectName="speech")
        bubble.setStyleSheet(f"background: {COLORS['panel']}; color: {COLORS['mint']};"
                             " font-size: 17px; font-weight: 700; padding: 16px 20px;"
                             " border-radius: 20px;")
        friend.addWidget(bubble, 0, Qt.AlignVCenter)
        friend.addStretch(1)
        lay.addLayout(friend)
        lay.addSpacing(30)
        row = QHBoxLayout()
        row.addStretch(1)
        self.lock = button("🔒  Lock a file", "lock", "pink")
        self.unlock = button("🔓  Unlock a file", "unlock")
        self.quit = button("Quit", "quit", "ghost")
        for b in (self.lock, self.unlock, self.quit):
            b.setMinimumWidth(180)
            row.addWidget(b)
            row.addSpacing(12)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(2)
        self.lock.clicked.connect(self.lock_clicked.emit)
        self.unlock.clicked.connect(self.unlock_clicked.emit)
        self.quit.clicked.connect(self.quit_clicked.emit)


class DropZone(QFrame):
    file_chosen = Signal(Path)

    def __init__(self, prompt: str, file_filter: str = "") -> None:
        super().__init__(objectName="dropzone")
        self.file_filter = file_filter
        self.setAcceptDrops(True)
        self.setMinimumHeight(170)
        self._style(False)
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        text = QLabel(prompt, alignment=Qt.AlignCenter, wordWrap=True)
        text.setStyleSheet(f"color: {COLORS['lavender']}; font-size: 18px; border: none;")
        lay.addWidget(text)
        self.choose = button("Choose file…", "choose", "butter")
        lay.addWidget(self.choose, 0, Qt.AlignHCenter)
        lay.addStretch(1)
        self.choose.clicked.connect(self._pick)

    def _style(self, hot: bool) -> None:
        color = COLORS["pink"] if hot else "#5a5478"
        self.setStyleSheet(f"#dropzone {{ border: 3px dashed {color}; border-radius: 22px;"
                           f" background: {COLORS['panel']}; }}")

    @staticmethod
    def _single_file(event) -> Path | None:
        urls = event.mimeData().urls() if event.mimeData() else []
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        return Path(urls[0].toLocalFile())

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._single_file(event):
            event.acceptProposedAction()
            self._style(True)

    def dragLeaveEvent(self, event) -> None:
        self._style(False)

    def dropEvent(self, event: QDropEvent) -> None:
        self._style(False)
        path = self._single_file(event)
        if path:
            event.acceptProposedAction()
            self.file_chosen.emit(path)

    def _pick(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a file", str(Path.home()),
                                              self.file_filter)
        if name:
            self.file_chosen.emit(Path(name))


class _FilePage(QWidget):
    back = Signal()

    def __init__(self, heading: str, prompt: str, hint: str, file_filter: str = "") -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(90, 40, 90, 40)
        lay.addWidget(title(heading))
        lay.addSpacing(10)
        self.zone = DropZone(prompt, file_filter)
        lay.addWidget(self.zone)
        self.message = QLabel(hint, objectName="message", alignment=Qt.AlignCenter, wordWrap=True)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.message.setStyleSheet(f"color: {COLORS['butter']}; font-size: 16px;")
        lay.addWidget(self.message)
        self.extra = QVBoxLayout()
        lay.addLayout(self.extra)
        lay.addStretch(1)
        self.back_button = button("← Back", "back", "ghost")
        lay.addWidget(self.back_button, 0, Qt.AlignHCenter)
        self.zone.file_chosen.connect(self.choose)
        self.back_button.clicked.connect(self.back.emit)

    def show_message(self, text: str) -> None:
        self.message.setText(text)

    def choose(self, path: Path) -> None:
        raise NotImplementedError


class LockPage(_FilePage):
    def __init__(self) -> None:
        super().__init__("🔒 Lock a file", "Drop a file here to lock it",
                         "The file gets replaced by its locked version.")
        self.keysheet = QLabel(objectName="keysheet", alignment=Qt.AlignCenter)
        self.keysheet.setFont(mono_font(14))
        self.keysheet.setStyleSheet(f"color: {COLORS['mint']};")
        self.extra.addWidget(self.keysheet)

    def choose(self, path: Path) -> None:
        self.keysheet.setText("")
        if not path.is_file():
            self.show_message(f"Can't find a file at {path}. (Folders don't count.)")
            return
        self.show_message("Spinning the rotors…")

        def work():
            dest = lock_in_place(path, master=load_fingerprint())
            return dest, read_annoyed(dest).settings

        run_in_thread(work, self._done, self._failed)

    def _done(self, result) -> None:
        dest, settings = result
        self.show_message(f"Locked! 🎉  Your file is now:\n{dest}\n\n"
                          "(The original was replaced. Hope you meant that.)")
        self.keysheet.setText(key_sheet(settings))

    def _failed(self, e: Exception) -> None:
        self.show_message(f"Couldn't lock it: {getattr(e, 'strerror', None) or e}")


class UnlockPage(_FilePage):
    start_gauntlet = Signal(Path)

    def __init__(self) -> None:
        super().__init__("🔓 Unlock a file", "Drop a .annoyed file here",
                         "Five games. Random order. Lose one and you go back one.",
                         "Locked files (*.annoyed);;All files (*)")

    def choose(self, path: Path) -> None:
        self.show_message("Checking the file…")
        run_in_thread(lambda: read_annoyed(path), lambda _locked: self._ok(path), self._failed)

    def _ok(self, path: Path) -> None:
        self.show_message("Five games. Random order. Lose one and you go back one.")
        self.start_gauntlet.emit(path)

    def _failed(self, e: Exception) -> None:
        self.show_message(str(e) if isinstance(e, CorruptFileError) else f"Couldn't open it: {e}")
