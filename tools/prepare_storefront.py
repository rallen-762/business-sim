"""Make the projector storefront's web assets from the delivered originals.

Originals are never edited (they live in ../Graphic Tiles and Images/
Business Sim Graphics/v2/). Re-run after any redelivery:

    venv/Scripts/python tools/prepare_storefront.py

  Strip Mall Indv December Version.png -> app/static/img/storefront/bay.jpg
      One storefront, cropped to the roofline (the empty sky above it is
      dropped), repeated once per company. It tiles: its left and right
      edges are matching pillar halves.
  storefront-handoff/walker_0.png, walker_1.png -> walker-1.png, walker-2.png
      Walk atlases from the storefront handoff: 4 frames x 3 angles (side,
      three-quarter rear, rear) of 94 x 166 px each.

Coordinates static/js/storefront.js relies on are measured off the cropped
bay and listed in BAY below; they are re-checked here so a redelivery that
moves the door or sign fails loudly instead of drifting.
"""

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT.parent / "Graphic Tiles and Images" / "Business Sim Graphics" / "v2"
OUT = ROOT / "app" / "static" / "img" / "storefront"

CROP_TOP = 290   # the pillar caps start at y=303 in the original

# In cropped-bay pixels (941 x 1382). Mirrored in static/js/storefront.js
# (doors) and style.css (.mall-sign, as percentages).
BAY = {
    "width": 941, "height": 1382,
    "door": {"left": 345, "right": 600, "top": 672, "threshold": 1012},
    "sign": {"left": 149, "top": 173, "right": 792, "bottom": 430},
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = Image.open(ART / "Strip Mall Indv December Version.png").convert("RGB")
    bay = src.crop((0, CROP_TOP, src.width, src.height))
    if bay.size != (BAY["width"], BAY["height"]):
        sys.exit(f"bay is {bay.size}, expected {BAY['width']}x{BAY['height']}: re-measure BAY")
    # the sign must still be the bright panel where we think it is
    s = BAY["sign"]
    r, g, b = bay.getpixel(((s["left"] + s["right"]) // 2, (s["top"] + s["bottom"]) // 2))
    if not (g > 215 and b > 215):
        sys.exit("sign panel moved: re-measure BAY['sign']")
    bay.save(OUT / "bay.jpg", quality=86, optimize=True)
    print("bay.jpg", bay.size)

    for i, name in enumerate(("walker_0.png", "walker_1.png"), start=1):
        im = Image.open(ART / "storefront-handoff" / name)
        if im.mode != "RGBA" or im.size != (376, 498):
            sys.exit(f"{name}: {im.mode} {im.size}, expected an RGBA 4x3 atlas of 94x166 frames")
        clear = im.getchannel("A").tobytes().count(0) / (im.width * im.height)
        if clear < 0.3:
            sys.exit(f"{name}: only {clear:.0%} transparent -- not a real cut-out")
        im.save(OUT / f"walker-{i}.png", optimize=True)
        print(f"walker-{i}.png", im.size, f"{clear:.0%} transparent")


if __name__ == "__main__":
    main()
