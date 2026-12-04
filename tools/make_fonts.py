"""Make the game's static fonts from Google Fonts' variable fonts (both SIL Open Font License).

    python -m pip install fonttools   # dev tool only, not an app dependency
    python tools/make_fonts.py

Writes assets/fonts/: Fredoka-SemiBold.ttf (title and headings), Nunito-Medium.ttf and Nunito-ExtraBold.ttf
(all other text; Kivy uses the second for bold=True), plus the OFL license texts. Kivy can't pick a weight
from a variable font, so fixed weights are cut here. Re-run only to change weights or update the fonts.
"""
import os
import sys
import tempfile
import urllib.request

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "fonts")
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
SOURCES = {"fredoka": "fredoka/Fredoka%5Bwdth%2Cwght%5D.ttf", "nunito": "nunito/Nunito%5Bwght%5D.ttf"}
WEIGHTS = [("fredoka", "Fredoka-SemiBold.ttf", {"wght": 600, "wdth": 100}),
           ("nunito", "Nunito-Medium.ttf", {"wght": 500}),
           ("nunito", "Nunito-ExtraBold.ttf", {"wght": 800})]
# Every non-ASCII character the game displays must exist in the fonts.
NEEDED = "·×é—€’…–"


def main():
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp()
    for family, path in SOURCES.items():
        urllib.request.urlretrieve(BASE + path, os.path.join(work, family + ".ttf"))
        urllib.request.urlretrieve(BASE + family + "/OFL.txt", os.path.join(OUT, f"OFL-{family.title()}.txt"))
    for family, name, axes in WEIGHTS:
        font = instantiateVariableFont(TTFont(os.path.join(work, family + ".ttf")), axes)
        missing = [ch for ch in NEEDED if ord(ch) not in font.getBestCmap()]
        if missing:
            sys.exit(f"{name} lacks {''.join(missing)}")
        font.save(os.path.join(OUT, name))
        print(f"{name}: {os.path.getsize(os.path.join(OUT, name)) // 1024} KB")


if __name__ == "__main__":
    main()
