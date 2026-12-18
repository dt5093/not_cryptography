"""Popups: the secret master key box, its Skip/Force choice, and the De-encrypt question."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout,
                               QWidget)

from notcrypto import audio
from notcrypto.desktop import DECRYPT_BUTTON, POPUP_TEXT, TITLE, clean_path
from notcrypto.fileformat import CorruptFileError, check_master
from notcrypto.masterkey import WrongMasterKey, load_fingerprint, matches, set_master_key
from notcrypto.ui.theme import COLORS, display_font, mascot_path, text_font
from notcrypto.ui.vault import Button, PathBox, Words, short_name
from notcrypto.ui.worker import run_in_thread


MARGINS = (32, 30, 32, 28)


def _title(text: str = "", name: str = "") -> QLabel:
    head = Words(text, name)
    head.setFont(display_font(26))
    return head


def _secret(name: str, placeholder: str) -> QLineEdit:
    e = QLineEdit(objectName=name, placeholderText=placeholder)
    e.setEchoMode(QLineEdit.Password)
    return e


class MasterChoiceDialog(QDialog):
    picked = Signal(str)

    def __init__(self, parent: QWidget | None, can_skip: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(*MARGINS)
        lay.setSpacing(24)
        self.setMinimumWidth(440)
        lay.addWidget(_title("Master key accepted. Now what?"))
        row = QHBoxLayout()
        row.setSpacing(12)
        self.skip = Button("Skip level", "mk-skip", "outline")
        self.skip.setEnabled(can_skip)
        if not can_skip:
            self.skip.setToolTip("Only works while you're playing a game.")
        self.force = Button("Force de-encrypt", "mk-force")
        row.addWidget(self.skip)
        row.addWidget(self.force)
        lay.addLayout(row)
        self.skip.clicked.connect(lambda: self._pick("skip"))
        self.force.clicked.connect(lambda: self._pick("force"))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_sound("ready")

    def _pick(self, choice: str) -> None:
        self.accept()
        self.picked.emit(choice)


class MasterKeyDialog(QDialog):
    """Set the master key (first use), or use it on a file or just to play a game.
    Shown with open(), never exec()."""

    chosen = Signal(str, Path, str)
    play_chosen = Signal()

    def __init__(self, parent: QWidget | None, path: Path | None, in_games: bool,
                 can_skip: bool | None = None, can_play: bool = False) -> None:
        super().__init__(parent)
        self.can_skip = in_games if can_skip is None else can_skip
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setMinimumWidth(520)
        self.path, self.in_games = path, in_games
        self.choice_dialog: MasterChoiceDialog | None = None
        self.mode = "unlock" if in_games or load_fingerprint() else "set"
        self.play: Button | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(*MARGINS)
        lay.setSpacing(12)
        head = _title(name="mk-title")
        lay.addWidget(head)

        if self.mode == "set":
            head.setText("Set your master key")
            note = QLabel("It will open every file you lock from now on.")
            note.setStyleSheet(f"color: {COLORS['secondary']};")
            lay.addWidget(note)
            self.new_key = _secret("new-key", "new master key")
            self.confirm_key = _secret("confirm-key", "type it again")
            lay.addWidget(self.new_key)
            lay.addWidget(self.confirm_key)
            save = Button("Save", "mk-save")
            lay.addWidget(save)
            save.clicked.connect(self._save)
            self.confirm_key.returnPressed.connect(save.click)
        else:
            if in_games and path is not None:
                head.setText(f"Master key for {short_name(path.name, 26)}")
            else:
                head.setText("Master key")
                row = QHBoxLayout()
                self.path_edit = QLineEdit(objectName="mk-path",
                                           placeholderText="/path/to/file.annoyed")
                browse = Button("Choose file…", "mk-browse", "outline", height=48)
                browse.clicked.connect(self._browse)
                row.addWidget(self.path_edit, 1)
                row.addWidget(browse)
                lay.addLayout(row)
            self.key = _secret("mk-key", "master key")
            lay.addWidget(self.key)
            self.unlock = Button("Unlock", "mk-unlock")
            lay.addWidget(self.unlock)
            self.unlock.clicked.connect(self._check)
            self.key.returnPressed.connect(self._enter)
            if can_play:
                self.play = Button("Just play a minigame", "mk-play", "outline")
                lay.addWidget(self.play)
                self.play.clicked.connect(self._check_to_play)
        for b in self.findChildren(Button):
            b.setAutoDefault(False)     # or Enter would press "Choose file…" as well

        self.message = Words("Esc to close.", "mk-message")
        self.message.setFont(text_font(15))
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.message.setStyleSheet(f"color: {COLORS['secondary']};")
        lay.addWidget(self.message)
        self.where = PathBox()
        lay.addWidget(self.where)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_sound("notice")

    def show_message(self, text: str, path: Path | None = None) -> None:
        self.message.setText(text)
        self.where.show_path(path)

    def _browse(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a locked file", "",
                                              "Locked files (*.annoyed);;All files (*)")
        if name:
            self.path_edit.setText(name)

    def _save(self) -> None:
        new = self.new_key.text()
        if new != self.confirm_key.text():
            audio.play_sound("error")
            self.show_message("Those don't match. Try again.")
            return
        try:
            set_master_key(new)
        except (ValueError, OSError) as e:
            audio.play_sound("error")
            self.show_message(str(e))
            return
        audio.play_sound("locked")
        self.show_message("Saved. Files you lock from now on will open with this key. Esc to close.")

    def _target(self) -> Path:
        if self.in_games and self.path is not None:
            return self.path
        return clean_path(self.path_edit.text())

    def _enter(self) -> None:
        """Enter does what you've filled in: no file means you're here to play."""
        wants_play = self.play is not None and not self.path_edit.text().strip()
        (self.play if wants_play else self.unlock).click()

    def _busy(self, busy: bool) -> None:
        for b in (self.unlock, self.play):
            if b is not None:
                b.setEnabled(not busy)

    def _check_to_play(self) -> None:
        key = self.key.text()
        self._busy(True)
        self.show_message("Checking…")

        def work() -> None:
            if not matches(key, load_fingerprint() or {}):
                raise WrongMasterKey("Wrong master key.")

        def done(_r) -> None:
            if self.isVisible():
                self.accept()
                self.play_chosen.emit()

        run_in_thread(work, done, self._rejected)

    def _check(self) -> None:
        target, key = self._target(), self.key.text()
        self._busy(True)
        self.show_message("Checking…")
        run_in_thread(lambda: check_master(target, key),
                      lambda _r: self._accepted(target, key), self._rejected)

    def _rejected(self, e: Exception) -> None:
        self._busy(False)
        audio.play_sound("error")
        if isinstance(e, (WrongMasterKey, CorruptFileError)):
            self.show_message(str(e))
        else:
            self.show_message(f"Couldn't open it: {getattr(e, 'strerror', None) or e}")

    def _accepted(self, target: Path, key: str) -> None:
        self._busy(False)
        if not self.isVisible():
            return
        self.show_message("Key accepted.")
        self.choice_dialog = MasterChoiceDialog(self, can_skip=self.can_skip)
        self.choice_dialog.picked.connect(lambda choice: self.chosen.emit(choice, target, key))
        self.choice_dialog.open()


class SkipQuizDialog(QDialog):
    """The master key box on the reading quiz: the right key skips it."""

    def __init__(self, parent: QWidget | None, path: Path | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setMinimumWidth(520)
        self.path = path            # a locked file you opened, whose own key works too
        lay = QVBoxLayout(self)
        lay.setContentsMargins(*MARGINS)
        lay.setSpacing(12)
        lay.addWidget(_title("Master key", "mk-title"))
        self.key = _secret("mk-key", "master key")
        lay.addWidget(self.key)
        self.skip = Button("Skip the quiz", "mk-skip-quiz")
        lay.addWidget(self.skip)
        self.message = Words("Esc to close.", "mk-message")
        self.message.setFont(text_font(15))
        self.message.setStyleSheet(f"color: {COLORS['secondary']};")
        lay.addWidget(self.message)
        self.skip.clicked.connect(self._check)
        self.key.returnPressed.connect(self.skip.click)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_sound("notice")

    def _check(self) -> None:
        key, path = self.key.text(), self.path
        self.skip.setEnabled(False)
        self.message.setText("Checking…")

        def work() -> None:
            if not matches(key, load_fingerprint() or {}):
                if path is None:
                    raise WrongMasterKey("Wrong master key.")
                check_master(path, key)

        run_in_thread(work, lambda _r: self.isVisible() and self.accept(), self._rejected)

    def _rejected(self, _e: Exception) -> None:
        self.skip.setEnabled(True)
        if self.isVisible():
            audio.play_sound("error")
        self.message.setText("Wrong master key.")


class NoDialog(QDialog):
    """What the Save button has to say."""

    def __init__(self, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setFixedWidth(300)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(*MARGINS)
        lay.setSpacing(26)
        self.answer = _title("No.", "no-answer")
        self.answer.setFont(display_font(64))
        self.answer.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.answer)
        self.ok = Button("OK", "no-ok")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        lay.addWidget(self.ok)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_sound("nope")


class DecryptDialog(QDialog):
    """Shown when someone double-clicks a locked file."""

    def __init__(self, parent: QWidget | None, name: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setFixedWidth(560)
        row = QHBoxLayout(self)
        row.setContentsMargins(*MARGINS)
        row.setSpacing(26)
        mascot = QLabel()
        ratio = self.devicePixelRatioF()
        picture = QPixmap(str(mascot_path())).scaledToWidth(round(92 * ratio),
                                                            Qt.SmoothTransformation)
        picture.setDevicePixelRatio(ratio)
        mascot.setPixmap(picture)
        row.addWidget(mascot, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(0)
        row.addLayout(col, 1)
        head = _title(POPUP_TEXT, "decrypt-title")
        head.setFont(display_font(21, weight=700))
        col.addWidget(head)
        col.addSpacing(12)
        file = QLabel(short_name(name, 38), objectName="decrypt-file")
        file.setFont(text_font(15))
        file.setStyleSheet(f"color: {COLORS['secondary']};")
        col.addWidget(file)
        col.addSpacing(24)
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        self.yes = Button(DECRYPT_BUTTON, "decrypt-yes")
        self.no = Button("Not now", "decrypt-no", "outline")
        self.yes.setDefault(True)
        buttons.addWidget(self.yes, 1)
        buttons.addWidget(self.no, 1)
        col.addLayout(buttons)
        self.yes.clicked.connect(self.accept)
        self.no.clicked.connect(self.reject)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        audio.play_sound("notice")


def ask_decrypt(parent: QWidget | None, name: str) -> bool:
    return DecryptDialog(parent, name).exec() == QDialog.Accepted
