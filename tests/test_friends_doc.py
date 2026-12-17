from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_friends_guide_names_the_linux_qt_library():
    """Qt's Linux window plugin won't start without libxcb-cursor0; friends need to be told."""
    assert "libxcb-cursor0" in (ROOT / "FRIENDS.md").read_text()
