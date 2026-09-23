"""Independent invariant checks for a bounded DE-style Hobilar finished proof."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    opt = p.parse_args()
    directory = opt.directory.resolve()
    manifest = json.loads((directory / "frames.json").read_text(encoding="utf-8"))
    source_dir = Path(manifest["sourceProof"])
    source_manifest = json.loads((source_dir / "proof-manifest.json").read_text(encoding="utf-8"))
    raw_by_key = {frame["key"]: frame for frame in source_manifest["frames"]}
    slope = manifest["settings"]["cutawaySlopePerPixel"]
    intercept = manifest["settings"]["cutawayIntercept"]
    rows = []
    for frame in manifest["frames"]:
        key = frame["key"]
        raw = raw_by_key[key]
        color = np.asarray(Image.open(directory / frame["image"]).convert("RGBA"), dtype=np.uint8)
        mask = np.asarray(Image.open(directory / frame["mask"]).convert("RGBA"), dtype=np.uint8)
        source = np.asarray(Image.open(source_dir / raw["color"]).convert("RGBA"), dtype=np.uint8)
        raw_mask = np.asarray(Image.open(source_dir / raw["mask"]).convert("RGBA"), dtype=np.uint8)
        x0, y0, x1, y1 = frame["cropBoundsTopOrigin"]
        if color.shape != mask.shape or color.shape[:2] != (y1 - y0, x1 - x0):
            raise AssertionError(f"{key}: crop dimensions disagree")
        if not np.array_equal(color[:, :, 3], mask[:, :, 3]):
            raise AssertionError(f"{key}: finished color/mask alpha mismatch")
        if np.any(mask[:, :, 2]):
            raise AssertionError(f"{key}: mask B is not zero")
        visible = mask[:, :, 3] > 0
        if not np.any(mask[:, :, 0][visible]):
            raise AssertionError(f"{key}: no selected team fabric")
        source_crop = source[y0:y1, x0:x1]
        raw_mask_crop = raw_mask[y0:y1, x0:x1]
        shadow_only = (source_crop[:, :, 3] == 0) & visible
        if not np.any(shadow_only):
            raise AssertionError(f"{key}: projected shadow contributes no new pixels")
        if np.any(mask[:, :, 0][shadow_only]):
            raise AssertionError(f"{key}: shadow-only pixels have team tint")
        if np.any(color[:, :, :3][shadow_only]):
            raise AssertionError(f"{key}: shadow-only pixels are not pure black")
        fully_opaque_body = source_crop[:, :, 3] == 255
        if np.any(fully_opaque_body) and not np.array_equal(
            color[:, :, :3][fully_opaque_body], source_crop[:, :, :3][fully_opaque_body]
        ):
            raise AssertionError(f"{key}: opaque donor beauty changed during finishing")
        if np.any(mask[:, :, 0] > raw_mask_crop[:, :, 0]):
            raise AssertionError(f"{key}: finishing added team selection")
        full_h = frame["sourceCanvas"][1]
        ground_y = (1 - frame["originalPivotBottomOrigin"][1]) * full_h
        expected_green = np.clip(np.rint(intercept +
                                          slope * (np.arange(y0, y1)[:, None] - ground_y)),
                                 0, 255).astype(np.uint8)
        expected_green = np.broadcast_to(expected_green, mask[:, :, 1].shape)
        if not np.array_equal(mask[:, :, 1][visible], expected_green[visible]):
            raise AssertionError(f"{key}: native cutaway G gradient differs")
        pivot_x = frame["croppedPivotBottomOrigin"][0] * color.shape[1] + x0
        pivot_top_y = (1 - frame["croppedPivotBottomOrigin"][1]) * color.shape[0] + y0
        if abs(pivot_x - frame["originalPivotBottomOrigin"][0] * frame["sourceCanvas"][0]) > 1e-6 or \
           abs(pivot_top_y - ground_y) > 1e-6:
            raise AssertionError(f"{key}: crop shifted the ground pivot")
        if not frame["pivotInsideCrop"] or frame["shadowAlphaMax"] > 149:
            raise AssertionError(f"{key}: pivot or shadow opacity invalid")
        if frame.get("shadowGroups") != ["rider", "horse", "shield"]:
            raise AssertionError(f"{key}: lance or pennant entered compact cavalry shadow")
        rows.append({"key": key, "shadowOnlyPixels": int(shadow_only.sum()),
                     "teamPixels": int(np.count_nonzero(mask[:, :, 0])),
                     "cropSize": frame["cropSize"],
                     "pivotPreserved": True, "alphaIdentical": True,
                     "blueZero": True, "cutawayGreenCorrect": True})
    if len(rows) != 3:
        raise AssertionError(f"Expected three bounded proof frames, got {len(rows)}")
    report = {"status": "pass", "frames": rows,
              "limitations": "Native Knight scale, timing/carrier mapping and full atlas remain unverified"}
    target = directory / "validation.json"
    if target.exists():
        raise FileExistsError(target)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
