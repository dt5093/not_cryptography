from pathlib import Path

from notcrypto import desktop
from notcrypto.app import main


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


def test_popup_text():
    assert desktop.POPUP_TEXT == "This file is encrypted with NC101, would you like to de-encrypt now?"


def test_clean_path_accepts_quotes_escapes_and_home():
    assert desktop.clean_path("'/tmp/a b.txt'") == Path("/tmp/a b.txt")
    assert desktop.clean_path("/tmp/a\\ b.txt") == Path("/tmp/a b.txt")
    assert desktop.clean_path("  ~/x.annoyed ") == Path.home() / "x.annoyed"
    assert desktop.clean_path("/tmp/it's ü.annoyed") == Path("/tmp/it's ü.annoyed")
