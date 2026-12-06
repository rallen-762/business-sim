"""Cut the celebrity endorser icons out of the delivered sheet.

Source: "Graphic Tiles and Images/Business Sim Graphics/v2/New Celebrity
Endorsers.png" -- a 3-row x 4-column sheet, one endorser per column in the
game's own order (athlete, musician, star, influencer). Robert chose the
MIDDLE row (2026-12-06). Each tile is cut at the edges measured off the sheet
(the 1px-wide gap strips between tiles), squared, and scaled to 256x256 over
the existing app/static/img/celebrities/<key>.png, so no template or code
changes are needed -- the keys are the game's CELEBRITIES.

Run: venv/Scripts/python tools/prepare_celebrities.py
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHEET = (ROOT.parent / "Graphic Tiles and Images" / "Business Sim Graphics" / "v2"
         / "New Celebrity Endorsers.png")
OUT = ROOT / "app" / "static" / "img" / "celebrities"

# Measured off the sheet: tile columns, and the three rows (top, bottom).
COLUMNS = [(19, 356), (379, 714), (735, 1072), (1094, 1427)]
ROWS = {1: (20, 358), 2: (375, 713), 3: (731, 1066)}
ROW = 2
KEYS = ("athlete", "musician", "star", "influencer")   # app.constants.CELEBRITIES
SIZE = 256
INSET = 2   # px shaved off every side, so no gap strip survives the crop


def main():
    sheet = Image.open(SHEET).convert("RGB")
    top, bottom = ROWS[ROW]
    for key, (left, right) in zip(KEYS, COLUMNS):
        box = (left + INSET, top + INSET, right - INSET, bottom - INSET)
        tile = sheet.crop(box)
        side = min(tile.size)                       # centre-crop to a square
        x0, y0 = (tile.width - side) // 2, (tile.height - side) // 2
        tile = tile.crop((x0, y0, x0 + side, y0 + side)).resize((SIZE, SIZE), Image.LANCZOS)
        tile.save(OUT / f"{key}.png", optimize=True)
        print(f"{key}: {box} -> {SIZE}x{SIZE}")


if __name__ == "__main__":
    main()
