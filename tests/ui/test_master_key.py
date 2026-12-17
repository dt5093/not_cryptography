import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton

from notcrypto.fileformat import lock_in_place
from notcrypto.games.piano import Melody
from notcrypto.masterkey import load_fingerprint, set_master_key
from notcrypto.ui import games
from notcrypto.ui.games.piano import PianoWidget

from .helpers import get_to_home, make_window, stub_games

KEY = "hunter22"


def locked_with_master(tmp_path, name="m.txt") -> Path:
    set_master_key(KEY)
    f = tmp_path / name
    f.write_text("treasure")
    return lock_in_place(f, master=load_fingerprint())


def dialog(w):
    return w.master_dialog


def find(widget, cls, name):
    return widget.findChild(cls, name)


def message(w):
    return find(dialog(w), QLabel, "mk-message").text()


def press_ctrl_d(qtbot, target):
    qtbot.keyClick(target, Qt.Key_D, Qt.ControlModifier)


def enter_key_and_wait_for_choice(qtbot, w, key=KEY, path: Path | None = None):
    d = dialog(w)
    if path is not None:
        find(d, QLineEdit, "mk-path").setText(str(path))
    find(d, QLineEdit, "mk-key").setText(key)
    qtbot.mouseClick(find(d, QPushButton, "mk-unlock"), Qt.LeftButton)
    qtbot.waitUntil(lambda: d.choice_dialog is not None and d.choice_dialog.isVisible(),
                    timeout=10000)
    return d.choice_dialog


def start_games(qtbot, w, path):
    get_to_home(qtbot, w)
    w.open_locked_file(path, ask=False)
    g = w.page("gauntlet")
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=5000)
    return g


def test_ctrl_d_on_terms_opens_dialog(qtbot):
    w = make_window(qtbot)
    press_ctrl_d(qtbot, w.page("terms").text)
    qtbot.waitUntil(lambda: dialog(w) is not None and dialog(w).isVisible(), timeout=2000)


def test_shortcuts_cover_both_control_keys_on_mac(qtbot):
    w = make_window(qtbot)
    keys = {s.key().toString() for s in w.master_shortcuts}
    assert "Ctrl+D" in keys
    if sys.platform == "darwin":
        assert "Meta+D" in keys


def test_ctrl_d_while_piano_has_focus(qtbot, monkeypatch, tmp_path):
    tiny = Melody("t", ["C4", "E4", "G4"], "hint")
    for game_id in list(games.GAME_WIDGETS):
        monkeypatch.setitem(games.GAME_WIDGETS, game_id,
                            lambda progress_label="": PianoWidget(progress_label, melody=tiny,
                                                                  boot_seconds=0))
    w = make_window(qtbot)
    g = start_games(qtbot, w, locked_with_master(tmp_path))
    piano = g.current_game
    qtbot.waitUntil(lambda: piano.hasFocus(), timeout=2000)
    press_ctrl_d(qtbot, piano)
    qtbot.waitUntil(lambda: dialog(w) is not None and dialog(w).isVisible(), timeout=2000)
    assert piano.model.progress == 0 and piano.keys.lit is None
    assert piano.paused


def test_first_use_sets_key(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_master_key()
    d = dialog(w)
    find(d, QLineEdit, "new-key").setText(KEY)
    find(d, QLineEdit, "confirm-key").setText(KEY)
    qtbot.mouseClick(find(d, QPushButton, "mk-save"), Qt.LeftButton)
    qtbot.waitUntil(lambda: "Saved" in message(w), timeout=5000)
    assert load_fingerprint() is not None


def test_mismatched_new_keys_rejected(qtbot):
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_master_key()
    d = dialog(w)
    find(d, QLineEdit, "new-key").setText(KEY)
    find(d, QLineEdit, "confirm-key").setText(KEY + "x")
    qtbot.mouseClick(find(d, QPushButton, "mk-save"), Qt.LeftButton)
    assert "don't match" in message(w)
    assert load_fingerprint() is None


def test_home_force_decrypt(qtbot, tmp_path):
    path = locked_with_master(tmp_path)
    w = make_window(qtbot)
    get_to_home(qtbot, w)
    w.open_master_key()
    choice = enter_key_and_wait_for_choice(qtbot, w, path=path)
    assert not find(choice, QPushButton, "mk-skip").isEnabled()
    qtbot.mouseClick(find(choice, QPushButton, "mk-force"), Qt.LeftButton)
    qtbot.waitUntil(lambda: (tmp_path / "m.txt").exists() and not path.exists(), timeout=10000)
    qtbot.waitUntil(lambda: "no games needed" in message(w), timeout=5000)


def test_skip_level_during_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None, None, None])
    w = make_window(qtbot)
    g = start_games(qtbot, w, locked_with_master(tmp_path))
    w.open_master_key()
    choice = enter_key_and_wait_for_choice(qtbot, w)
    qtbot.mouseClick(find(choice, QPushButton, "mk-skip"), Qt.LeftButton)
    qtbot.waitUntil(lambda: g.gauntlet.index == 1 and g.current_game is not None, timeout=5000)
    assert g.failures == 0
    assert g.current_game.progress_label == "Game 2/5"
    assert not dialog(w).isVisible()


def test_force_decrypt_during_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None, None])
    path = locked_with_master(tmp_path)
    w = make_window(qtbot)
    g = start_games(qtbot, w, path)
    w.open_master_key()
    choice = enter_key_and_wait_for_choice(qtbot, w)
    qtbot.mouseClick(find(choice, QPushButton, "mk-force"), Qt.LeftButton)
    qtbot.waitUntil(lambda: (tmp_path / "m.txt").exists() and not path.exists(), timeout=10000)
    qtbot.waitUntil(lambda: "FORCE DE-ENCRYPTED" in
                    g.findChild(QLabel, "g-message").text(), timeout=5000)
    assert "m.txt" in g.findChild(QLabel, "g-message").text()
    qtbot.wait(500)
    assert g.current_game is None and not g.running


def test_wrong_key_during_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None])
    w = make_window(qtbot)
    start_games(qtbot, w, locked_with_master(tmp_path))
    w.open_master_key()
    d = dialog(w)
    find(d, QLineEdit, "mk-key").setText("nope nope")
    qtbot.mouseClick(find(d, QPushButton, "mk-unlock"), Qt.LeftButton)
    qtbot.waitUntil(lambda: "Wrong master key" in message(w), timeout=10000)


def test_clock_paused_while_dialog_open(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None, None], time_limit=0.6)
    w = make_window(qtbot)
    g = start_games(qtbot, w, locked_with_master(tmp_path))
    w.open_master_key()
    qtbot.wait(1200)
    assert g.failures == 0
    dialog(w).reject()
    qtbot.wait(200)
    assert g.failures == 0 and not g.current_game.paused


def start_run_in_lobby(qtbot, w, path):
    get_to_home(qtbot, w)
    g = w.page("gauntlet")
    g.delay_ms = 300
    w.open_locked_file(path, ask=False)
    qtbot.waitUntil(lambda: g.running, timeout=5000)
    assert g.current_game is None
    return g


def test_next_game_waits_while_dialog_open_between_games(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None, None])
    w = make_window(qtbot)
    g = start_run_in_lobby(qtbot, w, locked_with_master(tmp_path))
    w.open_master_key()
    assert dialog(w).in_games and dialog(w).path == g.path
    qtbot.wait(700)
    assert g.current_game is None
    dialog(w).reject()
    qtbot.waitUntil(lambda: g.current_game is not None, timeout=5000)
    assert not g.current_game.paused


def test_force_between_games_ends_the_run(qtbot, monkeypatch, tmp_path):
    stub_games(monkeypatch, [None, None])
    path = locked_with_master(tmp_path)
    w = make_window(qtbot)
    g = start_run_in_lobby(qtbot, w, path)
    w.open_master_key()
    choice = enter_key_and_wait_for_choice(qtbot, w)
    assert not find(choice, QPushButton, "mk-skip").isEnabled()
    qtbot.mouseClick(find(choice, QPushButton, "mk-force"), Qt.LeftButton)
    qtbot.waitUntil(lambda: "FORCE DE-ENCRYPTED" in
                    g.findChild(QLabel, "g-message").text(), timeout=10000)
    qtbot.wait(500)
    assert g.current_game is None and not g.running
