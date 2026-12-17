from notcrypto import launcher
from notcrypto.app import main


def test_self_test_passes(capsys):
    assert launcher.self_test() == 0
    assert "self-test ok" in capsys.readouterr().out


def test_main_self_test_flag(capsys):
    assert main(["--self-test"]) == 0
