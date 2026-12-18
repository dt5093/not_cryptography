"""The window's pages before the games: T&C, the fake download, home, lock and unlock."""

from __future__ import annotations

import random
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFileDialog, QFrame, QLabel, QProgressBar, QTextBrowser,
                               QVBoxLayout)

from notcrypto import audio
from notcrypto.fileformat import CorruptFileError, lock_in_place, read_annoyed
from notcrypto.masterkey import load_fingerprint
from notcrypto.quiz import ASKED, Quiz
from notcrypto.terms import DISAGREE_PROMPTS, PACK_NAMES, TERMS_TEXT
from notcrypto.ui.art import MASCOT_SAYS, TAGLINE, WELCOME, key_sheet
from notcrypto.ui.icons import draw_icon
from notcrypto.ui.theme import COLORS, display_font, mascot_path, mono_font, text_font
from notcrypto.ui.vault import Button, PathBox, Segments, VaultScreen, short_name
from notcrypto.ui.worker import run_in_thread


SCROLL_NAG = "Scroll to the very bottom to wake up the Agree button."
DISAGREE = "I do not agree"


class TermsPage(VaultScreen):
    accepted = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.disagreements = 0
        self.panel.addWidget(self.heading("Before we begin, please read and agree to the "
                                          "following.", px=34))
        self.panel.addSpacing(24)
        self.text = QTextBrowser()
        self.text.setPlainText(TERMS_TEXT)
        self.text.document().setDocumentMargin(0)
        self.text.setViewportMargins(0, 0, 14, 0)
        self.text.setStyleSheet(f"QTextBrowser {{ border-bottom: 1px solid {COLORS['line']}; }}")
        self.set_type(self.text, text_font, 16)
        self.panel.addWidget(self.text, 1)
        self.nag = self.label(SCROLL_NAG, px=15, color="butter")
        self.nag.setContentsMargins(0, 18, 0, 14)
        self.panel.addWidget(self.nag)
        self.agree = Button("I agree", "agree")
        self.agree.setEnabled(False)
        self.disagree = Button(DISAGREE, "disagree", "outline")
        self.panel.addWidget(self.agree)
        self.panel.addSpacing(12)
        self.panel.addWidget(self.disagree)
        bar = self.text.verticalScrollBar()
        bar.valueChanged.connect(self._check_scroll)
        bar.rangeChanged.connect(self._check_scroll)
        self.agree.clicked.connect(self.accepted.emit)
        self.disagree.clicked.connect(self._on_disagree)

    def _check_scroll(self, *_args) -> None:
        bar = self.text.verticalScrollBar()
        if self.isVisible() and bar.value() >= bar.maximum() and not self.agree.isEnabled():
            audio.play_sound("ready")
            self.agree.setEnabled(True)
            self.nag.setText("Thank you for reading every word.")

    def read_again(self, missed: int) -> None:
        """You failed the quiz: back to the top, with the Agree button asleep again."""
        self.text.verticalScrollBar().setValue(0)
        self.agree.setEnabled(False)
        self.disagreements = 0
        self.disagree.setText(DISAGREE)
        self.nag.setText(f"You missed {missed} of {ASKED}. Read them again. All of them.")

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


class Answer(Button):
    """One answer. A double-click counts once, so it can't answer the next question too."""

    def mouseDoubleClickEvent(self, event) -> None:
        event.accept()


class QuizPage(VaultScreen):
    """Three questions about the terms. It only marks them at the end, and won't say which."""

    passed = Signal()
    failed = Signal(int)

    def __init__(self, rng: random.Random | None = None) -> None:
        super().__init__()
        self.rng = rng or random.Random()
        self.quiz = Quiz(self.rng)
        self.counter = self.label("", "quiz-counter", px=15, color="secondary")
        self.panel.addWidget(self.counter)
        self.panel.addSpacing(10)
        self.title = self.heading("", "quiz-question", px=34)
        self.panel.addWidget(self.title)
        self.panel.addStretch(1)
        self.buttons = [Answer("", f"answer-{i}", "outline", align=Qt.AlignLeft) for i in range(4)]
        for i, b in enumerate(self.buttons):
            if i:
                self.panel.addSpacing(12)
            b.clicked.connect(lambda _=False, b=b: self._answer(b.text()))
            self.panel.addWidget(b)
        self.panel.addSpacing(24)
        self.segments = Segments(ASKED, 0)
        self.panel.addWidget(self.segments)
        self.stage.addStretch(1)
        self.stage.addWidget(mark := self.label("?", px=150, maker=display_font, wrap=False))
        mark.setAlignment(Qt.AlignCenter)
        self.stage.addStretch(1)
        self.refresh()

    def start(self) -> None:
        if self.quiz.done:
            self.quiz = Quiz(self.rng, avoid=self.quiz.questions)
        self.refresh()

    def refresh(self) -> None:
        n = self.quiz.number
        self.counter.setText(f"Question {n + 1} of {ASKED}")
        self.title.setText(self.quiz.questions[n].text)
        for b, choice in zip(self.buttons, self.quiz.choices[n]):
            b.setText(choice)
        self.segments.show_progress(n)

    def _answer(self, choice: str) -> None:
        if self.quiz.done:
            return
        self.quiz.answer(choice)
        if not self.quiz.done:
            self.refresh()
        elif self.quiz.missed:
            audio.play_sound("lose")
            self.failed.emit(self.quiz.missed)
        else:
            audio.play_sound("win")
            self.passed.emit()


class DownloadPage(VaultScreen):
    """The dial turns from 0 to 99 as the "download" goes, then stops one short of done."""

    done = Signal()

    def __init__(self, fast: bool = False) -> None:
        super().__init__()
        self.run_s, self.stall_s = (0.3, 0.1) if fast else (6.0, 4.0)
        self.panel.addWidget(self.heading("Downloading game packs"))
        self.panel.addSpacing(28)
        self.bar = QProgressBar(maximum=100, textVisible=False)
        self.bar.setFixedHeight(6)
        self.bar.setStyleSheet("QProgressBar { background: rgba(237,241,236,46); border: none;"
                               " border-radius: 1px; } QProgressBar::chunk {"
                               f" background: {COLORS['butter']}; border-radius: 1px; }}")
        self.panel.addWidget(self.bar)
        self.panel.addSpacing(16)
        self.pack = self.label(" ", px=17)
        self.panel.addWidget(self.pack)
        self.panel.addSpacing(28)
        self.log = self.label("", px=13, color="secondary", maker=mono_font)
        self.log.setAlignment(Qt.AlignTop)
        self.panel.addWidget(self.log)
        self.panel.addStretch(1)
        self.stage.addStretch(1)
        self.percent = self.label("0%", px=72, maker=display_font, wrap=False)
        self.percent.setAlignment(Qt.AlignCenter)
        self.stage.addWidget(self.percent)
        self.stage.addStretch(1)
        self._timer = QTimer(self, interval=50)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._t0 = monotonic()
        self._packs_heard = 0
        self._timer.start()
        self._tick()

    def _tick(self) -> None:
        elapsed = monotonic() - self._t0
        progress = min(99.0, elapsed / self.run_s * 99)
        done_packs = min(len(PACK_NAMES), int(progress / 99 * len(PACK_NAMES)))
        if done_packs > self._packs_heard:
            self._packs_heard = done_packs
            audio.play_sound("tick")
        self.bar.setValue(int(progress))
        self.percent.setText(f"{int(progress)}%")
        self.log.setText("\n".join(f"{p}" for p in PACK_NAMES[:done_packs]))
        if progress < 99:
            self.pack.setText(f"Fetching {PACK_NAMES[min(done_packs, len(PACK_NAMES) - 1)]}")
        elif elapsed < self.run_s + self.stall_s:
            self.pack.setText("Finalizing… (this is the slow part) (it's always the slow part)")
        else:
            self._timer.stop()
            self.bar.setValue(100)
            audio.play_sound("ready")
            self.done.emit()


class HomePage(VaultScreen):
    lock_clicked = Signal()
    unlock_clicked = Signal()
    quit_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.panel.addWidget(self.heading(WELCOME, px=50, wrap=False))
        self.panel.addSpacing(28)
        self.panel.addWidget(self.label(TAGLINE))
        self.panel.addStretch(1)
        self.lock = Button("Lock a file", "lock", "primary", "lock", Qt.AlignLeft)
        self.unlock = Button("Unlock a file", "unlock", "outline", "unlock", Qt.AlignLeft)
        self.quit = Button("Quit", "quit", "text", "power", Qt.AlignLeft)
        for i, b in enumerate((self.lock, self.unlock, self.quit)):
            if i:
                self.panel.addSpacing(12)
            self.panel.addWidget(b)
        self.stage.addStretch(1)
        self.mascot = QLabel(objectName="mascot", alignment=Qt.AlignCenter)
        self._mascot = QPixmap(str(mascot_path()))
        self.stage.addWidget(self.mascot)
        self.stage.addSpacing(20)
        speech = self.label(MASCOT_SAYS, "speech", px=16, wrap=False)
        speech.setAlignment(Qt.AlignCenter)
        self.stage.addWidget(speech)
        self.stage.addStretch(1)
        self.lock.clicked.connect(self.lock_clicked.emit)
        self.unlock.clicked.connect(self.unlock_clicked.emit)
        self.quit.clicked.connect(self.quit_clicked.emit)

    def place(self) -> None:
        super().place()
        ratio = self.devicePixelRatioF()
        small = self._mascot.scaledToWidth(round(232 * self.scale * ratio), Qt.SmoothTransformation)
        small.setDevicePixelRatio(ratio)
        self.mascot.setPixmap(small)


class DropZone(QFrame):
    """The middle of the dial: drop a file on it, or choose one."""

    file_chosen = Signal(Path)

    def __init__(self, prompt: str, file_filter: str = "") -> None:
        super().__init__(objectName="dropzone")
        self.file_filter = file_filter
        self.hot = False
        self.setAcceptDrops(True)
        self.setFixedSize(356, 356)
        lay = QVBoxLayout(self)
        lay.setSpacing(0)
        lay.addSpacing(112)
        text = QLabel(prompt, alignment=Qt.AlignCenter)
        text.setFont(text_font(17, 500))
        lay.addWidget(text)
        lay.addSpacing(22)
        self.choose = Button("Choose file…", "choose")
        lay.addWidget(self.choose, 0, Qt.AlignHCenter)
        lay.addStretch(1)
        self.choose.clicked.connect(self._pick)

    def _heat(self, hot: bool) -> None:
        self.hot = hot
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        ring = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        edge = QColor(COLORS["pink"])
        edge.setAlphaF(1.0 if self.hot else 0.6)
        p.setPen(QPen(edge, 2, Qt.SolidLine if self.hot else Qt.DashLine))
        p.setBrush(QColor(38, 51, 46, 235) if self.hot else QColor(15, 21, 19, 190))
        p.drawEllipse(ring.adjusted(1, 1, -1, -1))
        draw_icon(p, "file", QRectF(self.width() / 2 - 22, ring.top() + 66, 44, 44),
                  COLORS["text"])
        p.end()

    @staticmethod
    def _single_file(event) -> Path | None:
        urls = event.mimeData().urls() if event.mimeData() else []
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        return Path(urls[0].toLocalFile())

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._single_file(event):
            event.acceptProposedAction()
            self._heat(True)

    def dragLeaveEvent(self, event) -> None:
        self._heat(False)

    def dropEvent(self, event: QDropEvent) -> None:
        self._heat(False)
        path = self._single_file(event)
        if path:
            event.acceptProposedAction()
            self.file_chosen.emit(path)

    def _pick(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a file", str(Path.home()),
                                              self.file_filter)
        if name:
            self.file_chosen.emit(Path(name))


class _FilePage(VaultScreen):
    back = Signal()

    def __init__(self, heading: str, prompt: str, hint: str, file_filter: str = "") -> None:
        super().__init__()
        self.panel.addWidget(self.heading(heading, px=50))
        self.panel.addSpacing(28)
        self.message = self.label(hint, "message")
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.panel.addWidget(self.message)
        self.panel.addSpacing(10)
        self.where = PathBox()
        self.panel.addWidget(self.where)
        self.extra = QVBoxLayout()
        self.panel.addLayout(self.extra)
        self.panel.addStretch(1)
        self.back_button = Button("Back", "back", "outline", "back")
        self.panel.addWidget(self.back_button, 0, Qt.AlignLeft)
        self.zone = DropZone(prompt, file_filter)
        self.stage.addWidget(self.zone, 0, Qt.AlignCenter)
        self.zone.file_chosen.connect(self.choose)
        self.back_button.clicked.connect(self.back.emit)

    def show_message(self, text: str, path: Path | None = None) -> None:
        self.message.setText(text)
        self.where.show_path(path)

    def choose(self, path: Path) -> None:
        raise NotImplementedError


class LockPage(_FilePage):
    def __init__(self) -> None:
        super().__init__("Lock a file", "Drop a file here to lock it",
                         "The file gets replaced by its locked version.")
        self.keysheet = self.label("", "keysheet", px=13, color="secondary", maker=mono_font)
        self.keysheet.setContentsMargins(0, 22, 0, 0)
        self.keysheet.hide()
        self.extra.addWidget(self.keysheet)

    def choose(self, path: Path) -> None:
        self.keysheet.hide()
        if not path.is_file():
            audio.play_sound("error")
            self.show_message("Can't find a file there. (Folders don't count.)", path)
            return
        self.show_message("Spinning the rotors…")

        def work():
            dest = lock_in_place(path, master=load_fingerprint())
            return dest, read_annoyed(dest).settings

        run_in_thread(work, self._done, self._failed)

    def _done(self, result) -> None:
        dest, settings = result
        audio.play_sound("locked")
        self.show_message(f"Locked. Your file is now {short_name(dest.name)}. "
                          "(The original was replaced. Hope you meant that.)", dest)
        self.keysheet.setText(key_sheet(settings))
        self.keysheet.show()

    def _failed(self, e: Exception) -> None:
        audio.play_sound("error")
        self.show_message(f"Couldn't lock it: {getattr(e, 'strerror', None) or e}")


class UnlockPage(_FilePage):
    start_gauntlet = Signal(Path)

    def __init__(self) -> None:
        super().__init__("Unlock a file", "Drop a .annoyed file here",
                         "Six games. Random order. Lose one and you go back one.",
                         "Locked files (*.annoyed);;All files (*)")

    def choose(self, path: Path) -> None:
        self.show_message("Checking the file…")
        run_in_thread(lambda: read_annoyed(path), lambda _locked: self._ok(path), self._failed)

    def _ok(self, path: Path) -> None:
        self.show_message("Six games. Random order. Lose one and you go back one.")
        self.start_gauntlet.emit(path)

    def _failed(self, e: Exception) -> None:
        audio.play_sound("error")
        self.show_message(str(e) if isinstance(e, CorruptFileError) else f"Couldn't open it: {e}")
