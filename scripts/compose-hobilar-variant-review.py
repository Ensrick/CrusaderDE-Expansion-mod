"""UNIT-05m/p review sheet from the rebake-v5-variantreview-* raw renders.

Rows: the 8 variants (pennant group first). Columns: idle, walk, attack-A thrust peak, each at
facings d00/d02/d04/d06. Team colour applied with the DE mask formula (red owner); every cell of a
column shares one crop box. Writes <out>/variants-review.png (1x native render scale, PPU82) and
variants-review-2x.png. Offline review only, not an in-game proof.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ["brown-pennant", "grey-pennant", "white-pennant", "black-pennant",
            "brown-plain", "grey-plain", "white-plain", "black-plain"]
DIRS = ["d00", "d02", "d04", "d06"]
ACTIONS = [("idle", "lc_idle_1_{d}_q000-001"), ("walk", "lc_walk_{d}_q000-001"),
           ("attack", "lc_stationary_attack_{d}_q007-017")]
TEAM = np.array([0.80, 0.11, 0.09])


def finish(color: Path, mask: Path) -> Image.Image:
    c = np.asarray(Image.open(color).convert("RGBA")).astype(float)
    m = np.asarray(Image.open(mask).convert("RGBA"))[:, :, 0:1].astype(float) / 255
    rgb = c[:, :, :3] * ((1 - m) + m * TEAM)
    return Image.fromarray(np.dstack([rgb, c[:, :, 3:]]).round().clip(0, 255).astype(np.uint8), "RGBA")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "output/sh2-hobilar/variant-review-v5")
    opt = ap.parse_args()
    columns = [(action, d, pattern.format(d=d)) for action, pattern in ACTIONS for d in DIRS]
    cells = {}
    for variant in VARIANTS:
        raw = ROOT / f"output/sh2-hobilar/rebake-v5-variantreview-{variant}/raw"
        for action, d, key in columns:
            cells[(variant, key)] = finish(raw / "color" / f"{key}.png", raw / "mask" / f"{key}_m.png")
    boxes = {}
    for _, _, key in columns:
        box = None
        for variant in VARIANTS:
            b = cells[(variant, key)].getchannel("A").getbbox()
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        boxes[key] = (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)
    widths = [boxes[k][2] - boxes[k][0] for _, _, k in columns]
    cell_h = max(b[3] - b[1] for b in boxes.values())
    left, head = 110, 30
    opt.out.mkdir(parents=True, exist_ok=True)
    for scale, name in ((1, "variants-review.png"), (2, "variants-review-2x.png")):
        sheet = Image.new("RGBA", (left + sum(widths) * scale, head + len(VARIANTS) * cell_h * scale), (112, 122, 92, 255))
        draw = ImageDraw.Draw(sheet)
        x = left
        for (action, d, key), w in zip(columns, widths):
            draw.text((x + 2, 2), action, fill=(255, 255, 255, 255))
            draw.text((x + 2, 15), d, fill=(230, 230, 230, 255))
            for row, variant in enumerate(VARIANTS):
                crop = cells[(variant, key)].crop(boxes[key])
                if scale != 1:
                    crop = crop.resize((crop.width * scale, crop.height * scale), Image.NEAREST)
                sheet.alpha_composite(crop, (x, head + row * cell_h * scale))
            x += w * scale
        for row, variant in enumerate(VARIANTS):
            draw.text((4, head + row * cell_h * scale + 4), variant, fill=(255, 255, 255, 255))
        sheet.save(opt.out / name)
        print(opt.out / name)


if __name__ == "__main__":
    main()
