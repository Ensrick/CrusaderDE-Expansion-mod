"""Read-only equal-scale review of the bounded Hobilar Standard Look A/B.

Compares two otherwise identical hidden Blender renders. The native Horse
Archer examples are a scale/style reference, not matched action frames.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/sh2-hobilar/lighting-ab-20260922"
NATIVE = ROOT / "output/color-detail-review/native-military"
META = ROOT / "output/color-detail-review/native-military-metadata.json"
PLAN = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"

mhc_path = OUT / "hobilar-idle-d01-medium-high-contrast.png"
none_path = OUT / "hobilar-idle-d01-none.png"
mhc = np.asarray(Image.open(mhc_path).convert("RGBA"), dtype=np.uint8)
none = np.asarray(Image.open(none_path).convert("RGBA"), dtype=np.uint8)
if not np.array_equal(mhc[:, :, 3], none[:, :, 3]):
    raise ValueError("A/B alpha differs; look is not the only variable")


def luma_metrics(pixels):
    rgb = pixels[:, :, :3].astype(np.float32)
    alpha = pixels[:, :, 3]
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    solid = alpha >= 224
    neutral = solid & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 35) & (luma >= 100)
    return {
        "solidPixels": int(solid.sum()),
        "solidLumaP10P50P90": np.percentile(luma[solid], [10, 50, 90]).round(2).tolist(),
        "solidBelow50Percent": round(float((luma[solid] < 50).mean() * 100), 2),
        "solidAbove245Percent": round(float((luma[solid] >= 245).mean() * 100), 2),
        "neutralLightLumaP10P50P90": np.percentile(luma[neutral], [10, 50, 90]).round(2).tolist()
        if neutral.any() else None,
    }


solid = mhc[:, :, 3] >= 224
delta = none[:, :, :3].astype(np.int16) - mhc[:, :, :3].astype(np.int16)
lumdelta = (delta.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[solid]
native_meta = {row["name"]: row for row in json.loads(META.read_text(encoding="utf8"))["sprites"]}
reference = {}
for name in ("body_horse_archer-4", "body_horse_archer-5", "body_knight-4"):
    reference[name] = luma_metrics(np.asarray(Image.open(NATIVE / f"{name}.png").convert("RGBA")))

report = {
    "scope": "same SH2 Hobilar idle pose d01, 45-degree turntable, 30-degree elevation, PPU82, neutral diffuse, two Standard Looks; no projected shadow in A/B",
    "alphaIdentical": True,
    "mediumHighContrast": luma_metrics(mhc),
    "none": luma_metrics(none),
    "noneMinusMediumHighContrastSolidLumaP10P50P90": np.percentile(lumdelta, [10, 50, 90]).round(2).tolist(),
    "differentSolidRgbPixelPercent": round(float((np.any(delta[solid] != 0, axis=1)).mean() * 100), 2),
    "nativeReferences": reference,
    "limitations": "Native frames are not verified action/facing matches; palette and horse coat differ. This A/B isolates Blender Look only, not light positions, exposure, or texture. Reference sprites include native shadows; Hobilar A/B beauty passes do not.",
}
(OUT / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf8")

plan = json.loads(PLAN.read_text(encoding="utf8"))
cx, cy_bottom = plan["settings"]["groundPivotBottomOriginNormalized"]
sources = [
    ("DE Horse Archer 4", NATIVE / "body_horse_archer-4.png", 64,
     [native_meta["body_horse_archer-4"]["pivot"]["x"], native_meta["body_horse_archer-4"]["pivot"]["y"]]),
    ("DE Horse Archer 5", NATIVE / "body_horse_archer-5.png", 64,
     [native_meta["body_horse_archer-5"]["pivot"]["x"], native_meta["body_horse_archer-5"]["pivot"]["y"]]),
    ("Hobilar High Contrast", mhc_path, 82, [cx, cy_bottom]),
    ("Hobilar Look None", none_path, 82, [cx, cy_bottom]),
]
cell_w, cell_h = 244, 310
sheet = Image.new("RGB", (cell_w * 4, cell_h), (120, 120, 120))
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default()
baseline = 265
draw.line((0, baseline, sheet.width, baseline), fill=(210, 210, 210))
for i, (label, path, ppu, pivot) in enumerate(sources):
    sprite = Image.open(path).convert("RGBA")
    a = np.asarray(sprite)[:, :, 3]
    ys, xs = np.where(a > 0)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    anchor_orig = (sprite.width * pivot[0], sprite.height * (1 - pivot[1]))
    sprite = sprite.crop((x0, y0, x1, y1))
    scale = 64 / ppu
    sprite = sprite.resize((round(sprite.width * scale), round(sprite.height * scale)), Image.Resampling.LANCZOS)
    anchor = 122 + cell_w * i
    left = round(anchor - (anchor_orig[0] - x0) * scale)
    top = round(baseline - (anchor_orig[1] - y0) * scale)
    sheet.paste(sprite, (left, top), sprite)
    draw.text((i * cell_w + 6, 8), label, fill="white", font=font)
    draw.text((i * cell_w + 6, 23), f"display PPU64; source {ppu}", fill="white", font=font)
    draw.ellipse((anchor - 2, baseline - 2, anchor + 2, baseline + 2), fill=(255, 70, 70))
sheet.save(OUT / "equal-scale-lighting-ab.png")
print(json.dumps({"metrics": str(OUT / "metrics.json"), "sheet": str(OUT / "equal-scale-lighting-ab.png"),
                  "candidateLumaMedian": [report["mediumHighContrast"]["solidLumaP10P50P90"][1],
                                          report["none"]["solidLumaP10P50P90"][1]],
                  "noneMinusHighContrastLuma": report["noneMinusMediumHighContrastSolidLumaP10P50P90"]}))
