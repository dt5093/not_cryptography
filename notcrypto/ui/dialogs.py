"""Popups: the secret master key box, its Skip/Force choice, and the De-encrypt question."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from notcrypto.desktop import DECRYPT_BUTTON, POPUP_TEXT, TITLE
from notcrypto.fileformat import CorruptFileError, check_master
from notcrypto.masterkey import WrongMasterKey, load_fingerprint, set_master_key
from notcrypto.ui.theme import COLORS
from notcrypto.ui.worker import run_in_thread


def clean_path(raw: str) -> Path:
    """Accept pasted paths: surrounding quotes, escaped spaces and ~ are all fine."""
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        s = s[1:-1]
    s = s.replace("\\ ", " ")
    return Path(s).expanduser()


def _button(text: str, name: str, kind: str | None = None) -> QPushButton:
    b = QPushButton(text, objectName=name)
    if kind:
        b.setProperty("kind", kind)
    return b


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
        lay.setContentsMargins(28, 24, 28, 24)
        head = QLabel("🗝  Master key accepted. Now what?", alignment=Qt.AlignCenter)
        head.setStyleSheet(f"color: {COLORS['butter']}; font-size: 20px; font-weight: 800;")
        lay.addWidget(head)
        row = QHBoxLayout()
        self.skip = _button("Skip level", "mk-skip")
        self.skip.setEnabled(can_skip)
        if not can_skip:
            self.skip.setToolTip("Only works while you're playing a game.")
        self.force = _button("Force de-encrypt", "mk-force", "butter")
        row.addWidget(self.skip)
        row.addWidget(self.force)
        lay.addLayout(row)
        self.skip.clicked.connect(lambda: self._pick("skip"))
        self.force.clicked.connect(lambda: self._pick("force"))

    def _pick(self, choice: str) -> None:
        self.accept()
        self.picked.emit(choice)


class MasterKeyDialog(QDialog):
    """Set the master key (first use), or use it on a file. Shown with open(), never exec()."""

    chosen = Signal(str, Path, str)

    def __init__(self, parent: QWidget | None, path: Path | None, in_games: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setMinimumWidth(520)
        self.path, self.in_games = path, in_games
        self.choice_dialog: MasterChoiceDialog | None = None
        self.mode = "unlock" if in_games or load_fingerprint() else "set"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        head = QLabel(alignment=Qt.AlignCenter, wordWrap=True, objectName="mk-title")
        head.setStyleSheet(f"color: {COLORS['butter']}; font-size: 20px; font-weight: 800;")
        lay.addWidget(head)

        if self.mode == "set":
            head.setText("🗝  Set your master key\n(it will open every file you lock from now on)")
            self.new_key = _secret("new-key", "new master key")
            self.confirm_key = _secret("confirm-key", "type it again")
            lay.addWidget(self.new_key)
            lay.addWidget(self.confirm_key)
            save = _button("Save", "mk-save", "butter")
            lay.addWidget(save)
            save.clicked.connect(self._save)
            self.confirm_key.returnPressed.connect(save.click)
        else:
            if in_games and path is not None:
                head.setText(f"🗝  Master key for {path.name}")
            else:
                head.setText("🗝  Master key")
                row = QHBoxLayout()
                self.path_edit = QLineEdit(objectName="mk-path",
                                           placeholderText="/path/to/file.annoyed")
                browse = _button("Choose file…", "mk-browse", "ghost")
                browse.clicked.connect(self._browse)
                row.addWidget(self.path_edit, 1)
                row.addWidget(browse)
                lay.addLayout(row)
            self.key = _secret("mk-key", "master key")
            lay.addWidget(self.key)
            self.unlock = _button("Unlock", "mk-unlock", "butter")
            lay.addWidget(self.unlock)
            self.unlock.clicked.connect(self._check)
            self.key.returnPressed.connect(self.unlock.click)

        self.message = QLabel("Esc to close.", objectName="mk-message", alignment=Qt.AlignCenter,
                              wordWrap=True)
        self.message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.message.setStyleSheet(f"color: {COLORS['lavender']};")
        lay.addWidget(self.message)

    def show_message(self, text: str) -> None:
        self.message.setText(text)

    def _browse(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a locked file", "",
                                              "Locked files (*.annoyed);;All files (*)")
        if name:
            self.path_edit.setText(name)

    def _save(self) -> None:
        new = self.new_key.text()
        if new != self.confirm_key.text():
            self.show_message("Those don't match. Try again.")
            return
        try:
            set_master_key(new)
        except (ValueError, OSError) as e:
            self.show_message(str(e))
            return
        self.show_message("Saved. Files you lock from now on will open with this key. Esc to close.")

    def _target(self) -> Path:
        if self.in_games and self.path is not None:
            return self.path
        return clean_path(self.path_edit.text())

    def _check(self) -> None:
        target, key = self._target(), self.key.text()
        self.unlock.setEnabled(False)
        self.show_message("Checking…")
        run_in_thread(lambda: check_master(target, key),
                      lambda _r: self._accepted(target, key), self._rejected)

    def _rejected(self, e: Exception) -> None:
        self.unlock.setEnabled(True)
        if isinstance(e, (WrongMasterKey, CorruptFileError)):
            self.show_message(str(e))
        else:
            self.show_message(f"Couldn't open it: {getattr(e, 'strerror', None) or e}")

    def _accepted(self, target: Path, key: str) -> None:
        self.unlock.setEnabled(True)
        if not self.isVisible():
            return
        self.show_message("Key accepted.")
        self.choice_dialog = MasterChoiceDialog(self, can_skip=self.in_games)
        self.choice_dialog.picked.connect(lambda choice: self.chosen.emit(choice, target, key))
        self.choice_dialog.open()


def ask_decrypt(parent: QWidget | None, name: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(TITLE)
    box.setIcon(QMessageBox.Question)
    box.setText(POPUP_TEXT)
    box.setInformativeText(name)
    yes = box.addButton(DECRYPT_BUTTON, QMessageBox.AcceptRole)
    box.addButton("Not now", QMessageBox.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes
