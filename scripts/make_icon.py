"""Draw the NC101 icon (the mascot hugging a padlock) and export png/icns/ico into assets/.

    python scripts/make_icon.py      (needs Pillow; icns needs macOS's iconutil)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
S = 1024


def draw(full_bleed: bool = False) -> Image.Image:
    """full_bleed: night background to every edge, no rim. macOS 26+ cuts its own rounded
    shape and shows a light plate through any transparent edge, so the Mac icon uses this."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if full_bleed:
        d.rectangle((0, 0, S, S), fill="#1e1b2e")
    else:
        # Background tile: night purple rounded square with a lavender rim
        d.rounded_rectangle((60, 60, S - 60, S - 60), radius=200, fill="#1e1b2e",
                            outline="#c9b8f0", width=18)
    # Padlock shackle (behind the body)
    d.rounded_rectangle((372, 250, 652, 560), radius=140, outline="#ffd166", width=56)
    # Mascot body: pink blob
    d.rounded_rectangle((232, 430, 792, 900), radius=190, fill="#f6b8d1")
    # Eyes (◕ ◕): white with dark pupils looking up-right
    for cx in (400, 624):
        d.ellipse((cx - 62, 560, cx + 62, 684), fill="#ffffff")
        d.ellipse((cx - 22, 580, cx + 46, 648), fill="#2a2238")
    # Smug little mouth
    d.arc((452, 660, 572, 750), start=20, end=160, fill="#2a2238", width=16)
    # Blush
    for cx in (318, 706):
        d.ellipse((cx - 44, 688, cx + 44, 732), fill="#ff8fb1")
    # Padlock body held in front, with keyhole
    d.rounded_rectangle((402, 740, 622, 920), radius=36, fill="#ffd166", outline="#2a2238", width=10)
    d.ellipse((488, 782, 536, 830), fill="#2a2238")
    d.rectangle((500, 815, 524, 880), fill="#2a2238")
    # Sparkles
    for x, y, r in ((190, 230, 26), (830, 300, 20), (840, 760, 16)):
        d.polygon([(x, y - r * 2), (x + r // 2, y), (x, y + r * 2), (x - r // 2, y)], fill="#7ee0c3")
        d.polygon([(x - r * 2, y), (x, y - r // 2), (x + r * 2, y), (x, y + r // 2)], fill="#7ee0c3")
    return img


def main() -> int:
    ASSETS.mkdir(exist_ok=True)
    img = draw()
    img.save(ASSETS / "icon.png")
    img.save(ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                         (128, 128), (256, 256)])
    if sys.platform == "darwin" and shutil.which("iconutil"):
        mac = draw(full_bleed=True)
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "icon.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                mac.resize((size, size), Image.LANCZOS).save(iconset / f"icon_{size}x{size}.png")
                mac.resize((size * 2, size * 2), Image.LANCZOS).save(
                    iconset / f"icon_{size}x{size}@2x.png")
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o",
                            str(ASSETS / "icon.icns")], check=True)
    print("wrote", ", ".join(p.name for p in sorted(ASSETS.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
