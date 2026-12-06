"""Render the game's flat icons from their SVG sources.

Dev-only, like shoot.py (needs Playwright + Chromium, which Render never
installs). Every set is written OVER the existing file names, so every firm's
saved `badge` / `avatar` keeps working with no migration (LESSONS_LEARNED #8):

    tools/badges.svg  ->  img/badges/logo-NN.png      256px, the team's colour
                          img/badges-ink/logo-NN.png  124px, dark ink, for lit billboards
    tools/icons.svg   ->  img/avatars/factory-NN.png  128px, mint
                          img/tiers/{entry,mid,premium}.png  128px, TIER_ACCENTS

    venv/Scripts/python tools/render_icons.py

Edit the SVG, re-run this; never edit the PNGs. Each output is checked to be a
real cut-out (RGBA with a real share of transparent pixels -- the old sets had
a dark square painted in, which showed as a box on every panel).
"""

import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.avatars import BADGE_COLOURS as _BY_FILE  # noqa: E402  -- the one source
from app.market_data import TIER_ACCENTS as _TIERS  # noqa: E402  -- the one source
TOOLS = ROOT / "tools"
OUT = ROOT / "app" / "static" / "img"

# One colour per badge, defined in app/avatars.py so the team's name on the
# Firm Dashboard glows in the same colour its badge is drawn in.
BADGE_COLOURS = {int(name[5:7]): colour for name, colour in _BY_FILE.items()}
INK = "#0B1B21"   # the banner's near-black
MINT = "#8AC5BF"  # the banner's pale mint
# Same colours as TIER_ACCENTS in app/market_data.py (imported, so they cannot drift).
TIER_COLOURS = {name.lower(): colour for name, colour in _TIERS.items()}

# (source svg, symbol id, colour, size, output path)
JOBS = (
    [("badges.svg", f"b{n}", c, 256, f"badges/logo-{n:02d}.png") for n, c in BADGE_COLOURS.items()]
    + [("badges.svg", f"b{n}", INK, 124, f"badges-ink/logo-{n:02d}.png") for n in BADGE_COLOURS]
    + [("icons.svg", f"a{n}", MINT, 128, f"avatars/factory-{n:02d}.png") for n in range(1, 11)]
    + [("icons.svg", f"t-{k}", c, 128, f"tiers/{k}.png") for k, c in TIER_COLOURS.items()]
)


def main():
    sources = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for src, symbol, colour, size, rel in JOBS:
            defs = sources.setdefault(src, (TOOLS / src).read_text(encoding="utf-8"))
            page.set_content(
                f"<html><body style='margin:0;background:transparent'>{defs}"
                f"<svg id='icon' width='{size}' height='{size}' "
                f"style='display:block;color:{colour};fill:currentColor'>"
                f"<use href='#{symbol}'/></svg></body></html>")
            out = OUT / rel
            page.locator("#icon").screenshot(path=str(out), omit_background=True)
            im = Image.open(out)
            alpha = im.getchannel("A").tobytes() if im.mode == "RGBA" else b""
            clear = alpha.count(0) / (size * size)
            if im.mode != "RGBA" or clear < 0.2:
                sys.exit(f"{rel}: mode {im.mode}, {clear:.0%} transparent -- not a clean cut-out")
            print(f"{rel:32} {im.size}  {clear:.0%} transparent")
        browser.close()


if __name__ == "__main__":
    main()
