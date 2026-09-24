"""UNIT-05j: contact sheet(s) from render-hobilar-attack-survey.py (one row per donor action)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = (58, 60, 64)


def font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("survey", type=Path)
    parser.add_argument("--actions", default="")
    parser.add_argument("--turntable", default="270")
    parser.add_argument("--name", default="")
    parser.add_argument("--scale", type=float, default=0.6)
    opt = parser.parse_args()
    data = json.loads((opt.survey / "survey.json").read_text(encoding="utf-8"))
    actions = [a for a in (opt.actions.split(",") if opt.actions else data["actions"]) if a]
    rows = [(a, data["actions"][a]) for a in actions]
    images = {(a, k): Image.open(opt.survey / r["images"][opt.turntable]).convert("RGBA")
              for a, entry in rows for k, r in enumerate(entry["rendered"])}
    boxes = [im.getchannel("A").getbbox() for im in images.values()]
    left, top = min(b[0] for b in boxes) - 6, min(b[1] for b in boxes) - 6
    right, bottom = max(b[2] for b in boxes) + 6, max(b[3] for b in boxes) + 6
    w, h = int((right - left) * opt.scale), int((bottom - top) * opt.scale)
    cols = max(len(entry["rendered"]) for _, entry in rows)
    small, big = font(13), font(16)
    sheet = Image.new("RGB", (190 + cols * (w + 4), 40 + len(rows) * (h + 34)), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), f"UNIT-05j donor survey, mount={data.get('mount', 'installed')}, turntable "
              f"{opt.turntable}, phases k/{data['renderPhases']} of each clip; el = spear elevation, "
              "hd = heading vs horse front (0 ahead, -90 rider's right)", fill="white", font=big)
    for r, (name, entry) in enumerate(rows):
        y = 36 + r * (h + 34)
        draw.text((8, y + 10), name.removeprefix("lc_"), fill="white", font=big)
        draw.text((8, y + 32), f"{entry['durationSeconds']:.2f}s {'loop' if entry['loop'] else 'once'}",
                  fill=(200, 200, 200), font=small)
        draw.text((8, y + 48), entry["horseClip"].removeprefix("horse_ha_"), fill=(200, 200, 200), font=small)
        for k, state in enumerate(entry["rendered"]):
            x = 190 + k * (w + 4)
            tile = Image.new("RGBA", (right - left, bottom - top), BG + (255,))
            tile.alpha_composite(images[name, k].crop((left, top, right, bottom)))
            sheet.paste(tile.convert("RGB").resize((w, h), Image.LANCZOS), (x, y + 30))
            draw.text((x + 2, y + 2), f"k{k} el {state['elevationDegrees']:.0f} hd {state['headingDegrees']:.0f}",
                      fill=(235, 225, 160), font=small)
    out = opt.survey / f"contact-{opt.name or 'all'}-t{opt.turntable}.png"
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
