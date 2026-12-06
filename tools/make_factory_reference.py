"""Build the reference sheet for ChatGPT's Level 4 factory request.

Lays the ten Level 3 (largest) factories out in a 3-column x 4-row grid on the
flat magenta the art guide uses, in design order 1-10 (cells 11 and 12 left
empty), so one prompt can ask for the next size up of all ten at once and keep
each design recognisable. Written beside the other delivered sheets, outside
the repo (it is an input to ChatGPT, not game art).

Run: venv/Scripts/python tools/make_factory_reference.py
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "app" / "static" / "img" / "factories"
OUT = ROOT.parent / "Graphic Tiles and Images" / "Business Sim Graphics" / "v2" / "factory-L3-reference.png"

COLS, ROWS = 3, 4
CELL_W, CELL_H = 640, 320            # 2:1 cells, like the factories themselves
NIGHT = (11, 27, 33, 255)           # the game's own ground: the sprites have see-through areas that only read on it


def main():
    sheet = Image.new("RGBA", (COLS * CELL_W, ROWS * CELL_H), NIGHT)
    for n in range(1, 11):
        art = Image.open(SRC / f"factory-{n:02d}-L3.png").convert("RGBA")
        scale = min(CELL_W * 0.86 / art.width, CELL_H * 0.86 / art.height)
        art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
        col, row = (n - 1) % COLS, (n - 1) // COLS
        x = col * CELL_W + (CELL_W - art.width) // 2
        y = row * CELL_H + CELL_H - art.height - round(CELL_H * 0.07)   # shared baseline
        sheet.alpha_composite(art, (x, y))
    sheet.convert("RGB").save(OUT)
    print("wrote", OUT, sheet.size)


if __name__ == "__main__":
    main()
