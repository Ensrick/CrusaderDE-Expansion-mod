"""Compare installed and scale-only Hobilar sprites at equal PPU64 world display.

This uses the real atlas frame 0 and extracted native sprites, without running
the game or rendering a new 3D pose. It is a scale aid, not an in-game verdict.
"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "output/color-detail-review/native-military"
NATIVE_META = ROOT / "output/color-detail-review/native-military-metadata.json"
INSTALLED = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923"


def atlas_frame(folder: Path, name: str) -> tuple[Image.Image, dict, float]:
    atlas = json.loads((folder / "atlas.json").read_text(encoding="utf-8"))
    frame = next(item for item in atlas["frames"] if item["name"] == name)
    image = Image.open(folder / "atlas.png").convert("RGBA")
    rect = frame["rect"]
    crop = image.crop((rect["x"], image.height - rect["y"] - rect["h"],
                       rect["x"] + rect["w"], image.height - rect["y"]))
    return crop, frame["pivot"], frame["pixelsPerUnit"]


def native_frame(meta: dict, name: str) -> tuple[Image.Image, dict, float]:
    frame = next(item for item in meta["sprites"] if item["name"] == name)
    return Image.open(NATIVE / (name + ".png")).convert("RGBA"), frame["pivot"], frame["ppu"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    meta = json.loads(NATIVE_META.read_text(encoding="utf-8"))
    sources = [
        ("Vanilla Knight", *native_frame(meta, "body_knight-0")),
        ("Vanilla Horse Archer", *native_frame(meta, "body_horse_archer-0")),
        ("Hobilar installed", *atlas_frame(INSTALLED, "body_knight-0")),
        ("Hobilar scale candidate", *atlas_frame(args.candidate, "body_knight-0")),
    ]
    cell_w, cell_h, baseline = 330, 385, 295
    sheet = Image.new("RGB", (cell_w * len(sources), cell_h), (75, 78, 75))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
        small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 12)
    except OSError:
        font = small = ImageFont.load_default()
    measurements = []
    for index, (label, image, pivot, ppu) in enumerate(sources):
        left = index * cell_w
        factor = 64.0 / ppu
        displayed = image.resize((round(image.width * factor), round(image.height * factor)),
                                 Image.Resampling.LANCZOS)
        pivot_x = round(pivot["x"] * displayed.width)
        pivot_y_top = round((1 - pivot["y"]) * displayed.height)
        x = left + cell_w // 2 - pivot_x
        y = baseline - pivot_y_top
        draw.line((left + 8, baseline, left + cell_w - 8, baseline), fill=(194, 196, 189), width=1)
        sheet.paste(displayed, (x, y), displayed)
        draw.ellipse((left + cell_w // 2 - 3, baseline - 3,
                      left + cell_w // 2 + 3, baseline + 3), fill=(220, 72, 72))
        draw.text((left + 9, 10), label, font=font, fill="white")
        draw.text((left + 9, 29), f"source PPU {ppu:g}; equal world display PPU64",
                  font=small, fill=(226, 226, 214))
        measurements.append({"label": label, "sourcePpu": ppu,
                             "nativeDisplaySize": [displayed.width, displayed.height],
                             "groundPivotDisplay": [pivot_x, pivot_y_top]})
    draw.text((10, 365), "Native frame 0 versus exact Hobilar Knight-carrier frame 0; pose and horse breed differ.",
              font=small, fill="white")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.output)
    print(json.dumps({"image": str(args.output.resolve()), "measurements": measurements}, indent=2))


if __name__ == "__main__":
    main()
