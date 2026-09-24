"""UNIT-05r: compose the shield close-up review sheets from render-hobilar-shield-closeup.py.

Writes, inside the close-up directory:
* shield-closeup-installed.png - per pose row, per facing: 4x close-up, plus the native
  1x crop and the same crop nearest-neighbour enlarged 4x, with the measurements;
* shield-correction-before-after.png - installed vs proposed correction close-ups (if any).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = (58, 60, 64)
TILE = 360
CROP = 90  # native pixels around the shield


def font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def on_bg(image: Image.Image) -> Image.Image:
    base = Image.new("RGBA", image.size, BG + (255,))
    base.alpha_composite(image.convert("RGBA"))
    return base.convert("RGB")


def summary(m: dict) -> str:
    return (f"forearm/plane {m['forearmToShieldPlaneAngleDegrees']:.1f} deg  "
            f"strap-axis {m['strapOriginToForearmAxis']:.1f}u  centre-axis {m['shieldCentreToForearmAxis']:.1f}u  "
            f"arm-shell gap {m['armSurfaceMinGapToShield']:.1f}u  arm verts through face {m.get('armVerticesThroughShell','?')}  hand-shell {m['handToShieldSurface']:.1f}u")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("closeup", type=Path)
    opt = parser.parse_args()
    manifest = json.loads((opt.closeup / "manifest.json").read_text(encoding="utf-8"))
    turns = manifest["turntables"]
    rows = manifest["rows"]
    installed = [row for row in rows if row["variant"] == "installed"]
    small, label = font(15), font(19)
    names = {0: "front", 45: "front-left", 90: "left side", 135: "rear-left"}
    cell_w = TILE + CROP + CROP * 2 + 30
    sheet = Image.new("RGB", (cell_w * len(turns) + 20, 60 + (TILE + 70) * len(installed)), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), "UNIT-05r shield close-up, installed 0.8.32 mount. Per facing: 4x close-up | "
              "native 1x crop | same crop x2 nearest. Units = donor units (sprite: 0.52 px/unit)",
              fill="white", font=label)
    for r, row in enumerate(installed):
        y = 50 + r * (TILE + 70)
        draw.text((10, y), f"{row['pose']}   " + summary(row["measure"]), fill=(235, 225, 160), font=small)
        for c, degrees in enumerate(turns):
            x = 10 + c * cell_w
            close = on_bg(Image.open(opt.closeup / row["images"][f"close{degrees}"])).resize((TILE, TILE))
            sheet.paste(close, (x, y + 40))
            draw.text((x + 4, y + 22), names.get(degrees, str(degrees)), fill="white", font=small)
            full = on_bg(Image.open(opt.closeup / row["images"][f"sprite{degrees}"]))
            fx, fy = row["images"][f"sprite{degrees}Focus"]
            box = (int(fx - CROP / 2), int(fy - CROP / 2), int(fx + CROP / 2), int(fy + CROP / 2))
            crop = full.crop(box)
            sheet.paste(crop, (x + TILE + 8, y + 40))
            sheet.paste(crop.resize((CROP * 2, CROP * 2), Image.NEAREST), (x + TILE + CROP + 14, y + 40))
    out = opt.closeup / "shield-closeup-installed.png"
    sheet.save(out)
    print(out)
    corrected = {row["pose"]: row for row in rows if row["variant"] == "corrected"}
    if not corrected:
        return
    tile = 300
    sheet = Image.new("RGB", (20 + tile * 2 * len(turns) + 10 * len(turns), 60 + (tile + 60) * len(installed)), BG)
    draw = ImageDraw.Draw(sheet)
    info = manifest["correction"]
    if info.get("mode") == "native":
        text = ("UNIT-05r proposed correction (NOT baked): left = installed 0.8.32, right = SH2-native mount "
                "(shield frame == Bip01 L Forearm frame, no aiming)")
    else:
        text = ("UNIT-05r proposed correction (NOT baked): left = installed, right = corrected. "
                f"Plane parallel to forearm (tilt removed {info['normalTiltRemovedDegrees']:.1f} deg in idle), "
                f"boss over forearm at {info['centreParam']:.2f}, rim {info['rimOffsetFromForearmAxis']}u off axis")
    draw.text((10, 10), text, fill="white", font=small)
    for r, row in enumerate(installed):
        y = 50 + r * (tile + 60)
        after = corrected[row["pose"]]
        draw.text((10, y), f"{row['pose']}  BEFORE " + summary(row["measure"]), fill=(235, 190, 170), font=small)
        draw.text((10, y + 18), f"{row['pose']}  AFTER  " + summary(after["measure"]), fill=(190, 235, 190), font=small)
        for c, degrees in enumerate(turns):
            x = 10 + c * (tile * 2 + 10)
            for k, source in enumerate((row, after)):
                image = on_bg(Image.open(opt.closeup / source["images"][f"close{degrees}"])).resize((tile, tile))
                sheet.paste(image, (x + k * tile, y + 40))
    out = opt.closeup / "shield-correction-before-after.png"
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
