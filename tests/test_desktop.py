from pathlib import Path

from notcrypto import desktop
from notcrypto.app import main
from notcrypto.fileformat import lock_in_place


def test_lock_in_place_flag(tmp_path, monkeypatch):
    notes = []
    monkeypatch.setattr(desktop, "notify", lambda t, m, **k: notes.append((t, m)))
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("A")
    b.write_text("B")
    assert main(["--lock-in-place", str(a), str(b)]) == 0
    assert not a.exists() and (tmp_path / "a.txt.annoyed").exists()
    assert (tmp_path / "b.txt.annoyed").exists()
    assert notes and "2 files" in notes[0][1]


def test_lock_in_place_flag_reports_errors(tmp_path, monkeypatch):
    notes = []
    monkeypatch.setattr(desktop, "notify", lambda t, m, **k: notes.append((t, m)))
    missing = tmp_path / "nope.txt"
    assert main(["--lock-in-place", str(missing)]) == 1
    assert "nope.txt" in notes[0][1]


def test_lock_in_place_uses_master_fingerprint(tmp_path, monkeypatch):
    from notcrypto import masterkey
    from notcrypto.fileformat import read_annoyed

    monkeypatch.setattr(desktop, "notify", lambda t, m, **k: None)
    masterkey.set_master_key("letmein")
    f = tmp_path / "f.txt"
    f.write_text("x")
    main(["--lock-in-place", str(f)])
    assert read_annoyed(tmp_path / "f.txt.annoyed").master == masterkey.load_fingerprint()


def test_open_declined_does_nothing(tmp_path, monkeypatch):
    f = tmp_path / "f.txt"
    f.write_text("x")
    locked = lock_in_place(f)
    asked, launched = [], []
    monkeypatch.setattr(desktop, "ask_decrypt", lambda name: asked.append(name) or False)
    monkeypatch.setattr(desktop, "start_unlock", lambda p: launched.append(p))
    assert main(["--open", str(locked)]) == 0
    assert asked == ["f.txt.annoyed"] and launched == []


def test_open_accepted_starts_unlock(tmp_path, monkeypatch):
    f = tmp_path / "f.txt"
    f.write_text("x")
    locked = lock_in_place(f)
    launched = []
    monkeypatch.setattr(desktop, "ask_decrypt", lambda name: True)
    monkeypatch.setattr(desktop, "start_unlock", lambda p: launched.append(p))
    main(["--open", str(locked)])
    assert launched == [locked]


def test_popup_text():
    assert desktop.POPUP_TEXT == "This file is encrypted with NC101, would you like to de-encrypt now?"


def test_command_file_quotes_paths(tmp_path):
    script = desktop.terminal_script(["/Applications/NC101.app/x", "/tmp/it's a file.annoyed"])
    assert script.startswith("#!/bin/sh\n")
    assert "'/tmp/it'\"'\"'s a file.annoyed'" in script
