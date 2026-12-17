from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_mac_icon_is_full_bleed():
    """macOS 26+ masks app icons itself; any transparent edge shows its light plate as
    white strips. Every pixel of the Mac icon, corners included, must be opaque."""
    Image = pytest.importorskip("PIL.Image")
    icns = Image.open(ROOT / "assets" / "icon.icns")
    w, h, scale = max(icns.info["sizes"], key=lambda s: s[0] * s[2])
    icns.size = (w, h)
    icns.load(scale=scale)
    img = icns.convert("RGBA")
    w, h = img.size
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (0, h // 2)):
        assert img.getpixel((x, y))[3] == 255, (x, y)
    assert img.getchannel("A").getextrema() == (255, 255)
