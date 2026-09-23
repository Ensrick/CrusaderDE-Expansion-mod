"""Validate exact color/mask alpha and compose Hobilar shield A/B sheets."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--proof-dir", type=Path,
                    default=ROOT / "output/sh2-hobilar/shield-team-render-proof-20260922-v2")
OUT = parser.parse_args().proof_dir.resolve()
manifest_path = OUT / "manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf8"))
if manifest["schema"] != "hobilar-shield-team-render-proof-v1" or len(manifest["rows"]) != 2:
    raise ValueError("Wrong two-facing shield proof")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


report = {"schema": "hobilar-shield-team-proof-validation-v1",
          "manifestSha256": sha256(manifest_path), "alphaExact": True,
          "maskRgbOnlyRed": True, "rows": []}
beauty_sheet = Image.new("RGB", (4 * 300, 2 * 260), (112, 112, 112))
beauty_draw = ImageDraw.Draw(beauty_sheet)
mask_sheet = Image.new("RGB", (2 * 300, 2 * 260), (112, 112, 112))
mask_draw = ImageDraw.Draw(mask_sheet)
for i, row in enumerate(manifest["rows"]):
    paths = {name: OUT / rel for name, rel in row["beauty"].items()}
    masks = {name: OUT / rel for name, rel in row["masks"].items()}
    images = {name: Image.open(path).convert("RGBA") for name, path in paths.items()}
    mimages = {name: Image.open(path).convert("RGBA") for name, path in masks.items()}
    arrays = {name: np.asarray(image) for name, image in images.items()}
    marrays = {name: np.asarray(image) for name, image in mimages.items()}
    first = next(iter(arrays.values()))
    if not all(np.array_equal(first[:, :, 3], array[:, :, 3])
               for array in list(arrays.values()) + list(marrays.values())):
        raise AssertionError(f"{row['frame']} color/mask alpha mismatch")
    if not all(np.count_nonzero(array[:, :, 1:3]) == 0 for array in marrays.values()):
        raise AssertionError(f"{row['frame']} mask leaked into green/blue")
    native_r = marrays["native"][:, :, 0]
    candidate_r = marrays["candidate"][:, :, 0]
    if np.any(candidate_r < native_r):
        raise AssertionError(f"{row['frame']} candidate removed existing team selection")
    extra = int(np.count_nonzero((candidate_r > 0) & (native_r == 0)))
    if extra <= 0:
        raise AssertionError(f"{row['frame']} shield face not selected")
    ys, xs = np.where(first[:, :, 3] > 0)
    crop = (max(0, int(xs.min()) - 4), max(0, int(ys.min()) - 4),
            min(512, int(xs.max()) + 5), min(512, int(ys.max()) + 5))
    order = ["red-native", "red-candidate", "blue-native", "blue-candidate"]
    for j, name in enumerate(order):
        sprite = images[name].crop(crop)
        x = j * 300 + (300 - sprite.width) // 2
        y = i * 260 + (260 - sprite.height) // 2 + 12
        beauty_sheet.paste(sprite, (x, y), sprite)
        beauty_draw.text((j * 300 + 6, i * 260 + 6),
                         f"d{row['direction']:02d} {name}", fill="white")
    for j, name in enumerate(("native", "candidate")):
        raw = marrays[name]
        shown = np.zeros_like(raw)
        shown[:, :, 0] = raw[:, :, 0]
        shown[:, :, 3] = raw[:, :, 3]
        sprite = Image.fromarray(shown, "RGBA").crop(crop)
        x = j * 300 + (300 - sprite.width) // 2
        y = i * 260 + (260 - sprite.height) // 2 + 12
        mask_sheet.paste(sprite, (x, y), sprite)
        mask_draw.text((j * 300 + 6, i * 260 + 6),
                       f"d{row['direction']:02d} {name} mask R", fill="white")
    report["rows"].append({"frame": row["frame"], "direction": row["direction"],
                           "alphaPixels": int(np.count_nonzero(first[:, :, 3])),
                           "newShieldTeamPixels": extra,
                           "beautySha256": {name: sha256(path) for name, path in paths.items()},
                           "maskSha256": {name: sha256(path) for name, path in masks.items()}})
beauty_sheet.save(OUT / "beauty-review-sheet.png")
mask_sheet.save(OUT / "mask-review-sheet.png")
(OUT / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
print(json.dumps({"validation": str(OUT / "validation.json"),
                  "newShieldTeamPixels": [row["newShieldTeamPixels"] for row in report["rows"]],
                  "alphaExact": report["alphaExact"]}, indent=2))
