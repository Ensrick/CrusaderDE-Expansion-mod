"""Magnify exact idle pennant source frames for a 12/6-o'clock wood-edge QA review.

This only reads offline proof images and manifests; it never writes an atlas or
game asset. Both panels use one identical 512-pixel crop for each direction.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    return parser.parse_args()


def load_row(folder: Path, direction: int) -> dict:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["pixelsPerUnit"] != 82 or manifest["angleDegrees"] != 62:
        raise ValueError("Comparison requires matched 62-degree PPU82 proof")
    return next(row for row in manifest["rows"]
                if row["direction"] == direction and row["phase"] == [0, 1])


def main() -> None:
    opt = args()
    baseline, candidate = opt.baseline.resolve(), opt.candidate.resolve()
    font = ImageFont.load_default()
    zoom = 5
    crop_size = (70, 92)
    panels = []
    for direction in (6, 7):
        old, new = load_row(baseline, direction), load_row(candidate, direction)
        old_point = old["flagContactPixels"]["clothUpper"]
        new_point = new["flagContactPixels"]["clothUpper"]
        center_x = round((old_point[0] + new_point[0]) / 2)
        center_y = round((old_point[1] + new_point[1]) / 2) + 23
        box = (center_x - crop_size[0] // 2, center_y - 17,
               center_x + crop_size[0] // 2, center_y - 17 + crop_size[1])
        for label, folder, row in (("12 o'clock: installed 0.8.13", baseline, old),
                                   ("6 o'clock: opposite wood edge", candidate, new)):
            color = Image.open(folder / row["candidateColor"]).convert("RGBA")
            if color.size != (512, 512):
                raise ValueError(f"Unexpected 512px source frame: {folder}")
            tile = Image.new("RGBA", color.size, (69, 71, 74, 255))
            tile.alpha_composite(color)
            cropped = tile.crop(box).resize((crop_size[0] * zoom, crop_size[1] * zoom),
                                            Image.Resampling.NEAREST)
            panels.append((f"d{direction:02d} {label}", cropped))
    width, height = panels[0][1].size
    sheet = Image.new("RGB", (2 * width + 24, 2 * (height + 30) + 12), (46, 48, 51))
    draw = ImageDraw.Draw(sheet)
    for index, (label, panel) in enumerate(panels):
        x = 8 + (index % 2) * (width + 8)
        y = 8 + (index // 2) * (height + 30)
        draw.text((x, y), label, font=font, fill="white")
        sheet.paste(panel.convert("RGB"), (x, y + 19))
    output = candidate / "flag-side-baseline-vs-6oclock.png"
    sheet.save(output)
    print(output)


if __name__ == "__main__":
    main()
