"""UNIT-05m/p review sheet: eight coat/pennant variants x preview facings, team-coloured.

Reads <preview>/preview.json from render-hobilar-variant-preview.py, applies the DE team-mask
formula rgb * ((1 - m) + m * team) with a red owner colour, crops every variant of a facing to
one shared box, and writes <preview>/review/variants-sheet.png (native PPU82 size, 2x nearest)
plus variants-sheet-native.png (1x). Offline review only; not an in-game proof.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

TEAM = (0.80, 0.11, 0.09)
ORDER = ("brown", "grey", "white", "black")


def finish(color: Path, mask: Path) -> Image.Image:
    rgba = Image.open(color).convert("RGBA")
    m = Image.open(mask).convert("RGBA").getchannel("R")
    out = Image.new("RGBA", rgba.size)
    src, msk = rgba.load(), m.load()
    dst = out.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            pr, pg, pb, pa = src[x, y]
            if pa == 0:
                continue
            k = msk[x, y] / 255.0
            dst[x, y] = (round(pr * ((1 - k) + k * TEAM[0])), round(pg * ((1 - k) + k * TEAM[1])),
                         round(pb * ((1 - k) + k * TEAM[2])), pa)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    opt = parser.parse_args()
    report = json.loads((opt.preview / "preview.json").read_text(encoding="utf-8"))
    keys = list(dict.fromkeys(item["key"] for item in report["renders"]))
    finished = {(item["key"], item["variant"]): finish(Path(item["color"]), Path(item["mask"]))
                for item in report["renders"]}
    columns = [f"{coat}-{state}" for state in ("pennant", "plain") for coat in ORDER]
    boxes = {}
    for key in keys:
        bbox = None
        for name in columns:
            box = finished[(key, name)].getchannel("A").getbbox()
            bbox = box if bbox is None else (min(bbox[0], box[0]), min(bbox[1], box[1]),
                                             max(bbox[2], box[2]), max(bbox[3], box[3]))
        boxes[key] = (bbox[0] - 4, bbox[1] - 4, bbox[2] + 4, bbox[3] + 4)
    cell_w = max(b[2] - b[0] for b in boxes.values())
    cell_h = max(b[3] - b[1] for b in boxes.values())
    label_h, left_w = 16, 150
    out_dir = opt.preview / "review"
    out_dir.mkdir(exist_ok=True)
    for scale, name in ((1, "variants-sheet-native.png"), (2, "variants-sheet.png")):
        sheet = Image.new("RGBA", (left_w + len(columns) * cell_w * scale,
                                   label_h + len(keys) * cell_h * scale), (118, 128, 96, 255))
        draw = ImageDraw.Draw(sheet)
        for c, column in enumerate(columns):
            draw.text((left_w + c * cell_w * scale + 3, 2), column, fill=(255, 255, 255, 255))
        for r, key in enumerate(keys):
            draw.text((3, label_h + r * cell_h * scale + 3), key, fill=(255, 255, 255, 255))
            for c, column in enumerate(columns):
                crop = finished[(key, column)].crop(boxes[key])
                if scale != 1:
                    crop = crop.resize((crop.width * scale, crop.height * scale), Image.NEAREST)
                sheet.alpha_composite(crop, (left_w + c * cell_w * scale, label_h + r * cell_h * scale))
        sheet.save(out_dir / name)
        print(out_dir / name)


if __name__ == "__main__":
    main()
