"""Compose four equal-scale Knight proof renders into a labelled 2x2 review sheet."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    target = folder / "comparison.png"
    if target.exists():
        parser.error(f"Refusing to overwrite existing review: {target}")
    cells = [("SHC2 Templar: foot", "shc2-foot.png"),
             ("SHC2 Templar: mounted", "shc2-mounted.png"),
             ("SH3 Champion: foot", "sh3-foot.png"),
             ("SH3 Champion: mounted", "sh3-mounted.png")]
    images = [Image.open(folder / name).convert("RGBA") for _, name in cells]
    if len({im.size for im in images}) != 1:
        raise ValueError("Proof images must use exactly one pixel/world scale")
    width, height = images[0].size
    band = 34
    review = Image.new("RGB", (width * 2, (height + band) * 2), (48, 50, 56))
    draw = ImageDraw.Draw(review)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
    for i, ((label, _), png) in enumerate(zip(cells, images)):
        x = (i % 2) * width
        y = (i // 2) * (height + band)
        draw.rectangle((x, y, x + width - 1, y + band - 1), fill=(27, 30, 35))
        draw.text((x + 10, y + 5), label, fill=(240, 242, 245), font=font)
        review.paste(png, (x, y + band), png)
    review.save(target)
    print(target)


if __name__ == "__main__":
    main()
