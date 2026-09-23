"""Compare bounded Hobilar proof PNGs to extracted DE Knight sprites at PPU64.

Read-only analysis of existing PNGs; writes ignored JSON and a ground-pivot
aligned contact sheet. It does not render, launch Blender, or touch the game.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "output/color-detail-review/native-military"
NATIVE_META = ROOT / "output/color-detail-review/native-military-metadata.json"
HOBILAR = ROOT / "output/sh2-hobilar/finished-proof-compact-20260922-225743"
OUT = ROOT / "output/sh2-hobilar/native-scale-audit-20260922"
OUT.mkdir(parents=True, exist_ok=True)


def bbox(mask):
    ys, xs = np.nonzero(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None


def robust_bbox(mask, min_pixels=8):
    rows = np.flatnonzero(mask.sum(axis=1) >= min_pixels)
    cols = np.flatnonzero(mask.sum(axis=0) >= min_pixels)
    return [int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1] if len(rows) and len(cols) else None


def metrics(path, ppu, pivot):
    pixels = np.asarray(Image.open(path).convert("RGBA"), dtype=np.uint8)
    rgb, alpha = pixels[:, :, :3], pixels[:, :, 3]
    solid = alpha >= 224
    luma = rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722
    luma_values = luma[solid]
    neutral = solid & (rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int) <= 35) & (luma >= 100)
    shadow = (alpha >= 90) & (alpha <= 170) & (rgb.max(axis=2) <= 25)
    shadow_core = (alpha >= 146) & (alpha <= 150) & (rgb.max(axis=2) <= 2)
    full = bbox(alpha > 0)
    opaque = bbox(solid)
    core = robust_bbox(solid)
    w, h = Image.open(path).size
    return {
        "file": str(path), "size": [w, h], "ppu": ppu,
        "pivotBottomOrigin": pivot,
        "alphaBounds": full, "opaqueBounds": opaque, "robustOpaqueBounds": core,
        "robustOpaqueSizeAtNativePPU64": [(core[2] - core[0]) * 64 / ppu,
                                          (core[3] - core[1]) * 64 / ppu] if core else None,
        "solidPixelCount": int(solid.sum()),
        "solidLumaP10P50P90": [round(float(x), 2) for x in np.percentile(luma_values, [10, 50, 90])],
        "neutralLightLumaP10P50P90": [round(float(x), 2) for x in np.percentile(luma[neutral], [10, 50, 90])]
                                       if neutral.any() else None,
        "compactBlackShadowPixels": int(shadow.sum()),
        "compactBlackShadowBounds": bbox(shadow),
        "blackShadowCorePixels": int(shadow_core.sum()),
        "blackShadowCoreBounds": bbox(shadow_core),
        "blackShadowCoreToSolidRatio": round(float(shadow_core.sum() / solid.sum()), 4),
    }


native_meta = json.loads(NATIVE_META.read_text(encoding="utf8"))
native_records = {x["name"]: x for x in native_meta["sprites"]}
hobilar_meta = json.loads((HOBILAR / "frames.json").read_text(encoding="utf8"))
native_rows = []
for index in range(8):
    name = f"body_knight-{index}"
    source = native_records[name]
    native_rows.append(metrics(NATIVE / f"{name}.png", source["ppu"],
                               [source["pivot"]["x"], source["pivot"]["y"]]))
horse_archer_rows = []
for index in range(8):
    name = f"body_horse_archer-{index}"
    source = native_records[name]
    horse_archer_rows.append(metrics(NATIVE / f"{name}.png", source["ppu"],
                                     [source["pivot"]["x"], source["pivot"]["y"]]))
hobilar_rows = [metrics(HOBILAR / row["image"], hobilar_meta["settings"]["pixelsPerUnit"],
                        row["croppedPivotBottomOrigin"])
                for row in hobilar_meta["frames"]]
report = {
    "purpose": "equal-world-scale offline comparison, not an action/facing equivalence claim",
    "reference": "extracted DE body_knight-0..7 and body_horse_archer-0..7, both PPU64",
    "candidate": "three bounded Hobilar finished proof frames at provisional PPU82",
    "method": "solid alpha>=224; robust bounds require >=8 solid pixels per row/column, reducing thin sword/spear influence; shadow is black RGB<=25 with alpha 90..170",
    "nativeKnight": native_rows, "nativeHorseArcher": horse_archer_rows, "hobilar": hobilar_rows,
    "limitations": "Knight 0..7 action/facing labels are unverified; Hobilar samples are attacks and death at d07; rider/horse poses and equipment differ",
}
(OUT / "measurements.json").write_text(json.dumps(report, indent=2), encoding="utf8")

names = ["body_knight-0", "body_knight-1", "body_horse_archer-0", "body_horse_archer-1",
         "lc_canter_attack_d07_f006", "lc_stationary_attack_d07_f011"]
paths = [NATIVE / f"{name}.png" if name.startswith("body_") else HOBILAR / f"{name}.png"
         for name in names]
ppus = [64, 64, 64, 64, 82, 82]
pivots = [[native_records[name]["pivot"]["x"], native_records[name]["pivot"]["y"]]
          if name.startswith("body_") else
          next(row["croppedPivotBottomOrigin"] for row in hobilar_meta["frames"] if row["key"] == name)
          for name in names]
sheet = Image.new("RGB", (1260, 320), (127, 127, 127))
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default()
baseline = 272
draw.line((0, baseline, sheet.width, baseline), fill=(215, 215, 215), width=1)
for i, (name, path, ppu, pivot) in enumerate(zip(names, paths, ppus, pivots)):
    sprite = Image.open(path).convert("RGBA")
    if ppu != 64:
        sprite = sprite.resize((round(sprite.width * 64 / ppu), round(sprite.height * 64 / ppu)),
                               Image.Resampling.LANCZOS)
    anchor_x = 100 + i * 210
    left = round(anchor_x - sprite.width * pivot[0])
    top = round(baseline - sprite.height * (1 - pivot[1]))
    sheet.paste(sprite, (left, top), sprite)
    draw.text((i * 210 + 5, 10), name, fill="white", font=font)
    draw.text((i * 210 + 5, 25), f"source PPU {ppu}; displayed at PPU 64", fill="white", font=font)
    draw.ellipse((anchor_x - 2, baseline - 2, anchor_x + 2, baseline + 2), fill=(255, 80, 80))
sheet.save(OUT / "equal-world-scale.png")
print(json.dumps({"report": str(OUT / "measurements.json"), "sheet": str(OUT / "equal-world-scale.png"),
                  "nativeRobustHeights": [round(x["robustOpaqueSizeAtNativePPU64"][1], 1) for x in native_rows],
                  "nativeHorseArcherRobustHeights": [round(x["robustOpaqueSizeAtNativePPU64"][1], 1) for x in horse_archer_rows],
                  "hobilarRobustHeights": [round(x["robustOpaqueSizeAtNativePPU64"][1], 1) for x in hobilar_rows]}))
