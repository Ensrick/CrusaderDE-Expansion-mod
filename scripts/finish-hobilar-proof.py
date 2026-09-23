"""Finish bounded Hobilar color/mask proofs with DE-style shadow and cutaway.

Uses the measured native shadow opacity and green-channel gradient from
WORLD_GRAPHICS_PIPELINE.md. Inputs are real posed mesh projection triangles
from render-hobilar-color-mask-proof.py. This remains a candidate visual proof;
Hobilar PPU, native action mapping and full atlas coverage are not settled.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


SHADOW_ALPHA = 149
GREEN_INTERCEPT = 189.84
GREEN_SLOPE_NATIVE_64 = 2.23457
SUPERSAMPLE = 3


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--ppu", type=float, default=82.0, help="Provisional pixels per Unity unit")
    opt = p.parse_args()
    source_dir, target_dir = opt.input.resolve(), opt.output.resolve()
    if target_dir.exists():
        raise FileExistsError(target_dir)
    if not 32 <= opt.ppu <= 256:
        raise ValueError("PPU outside expected candidate range")
    proof = json.loads((source_dir / "proof-manifest.json").read_text(encoding="utf-8"))
    if len(proof["frames"]) != 3:
        raise ValueError("Expected three bounded color/mask proof frames")
    target_dir.mkdir(parents=True)
    report = {
        "schema": "hobilar-finished-proof-v1",
        "sourceProof": str(source_dir),
        "status": "bounded DE-style candidate; no atlas or install",
        "settings": {"shadowAlpha": SHADOW_ALPHA,
                     "shadowSlopeWorld": [0.035, -0.09],
                     "shadowUnionSupersample": SUPERSAMPLE,
                     "cutawayIntercept": GREEN_INTERCEPT,
                     "cutawaySlopePerPixel": GREEN_SLOPE_NATIVE_64 * 64 / opt.ppu,
                     "pixelsPerUnit": opt.ppu,
                     "outline": False},
        "frames": [],
    }
    for item in proof["frames"]:
        name = item["key"]
        if item.get("shadowGroups") != ["rider", "horse", "shield"]:
            raise AssertionError(f"{name}: shadow groups do not match native cavalry style")
        color = Image.open(source_dir / item["color"]).convert("RGBA")
        raw_mask = Image.open(source_dir / item["mask"]).convert("RGBA")
        if color.size != raw_mask.size or color.getchannel("A").tobytes() != raw_mask.getchannel("A").tobytes():
            raise AssertionError(f"{name}: raw color/mask alpha mismatch")
        w, h = color.size
        triangles = json.loads((source_dir / item["shadowGeometry"]).read_text(encoding="utf-8"))
        if len(triangles) != item["shadowTriangleCount"]:
            raise AssertionError(f"{name}: shadow triangle count changed")
        union = Image.new("L", (w * SUPERSAMPLE, h * SUPERSAMPLE))
        draw = ImageDraw.Draw(union)
        for triangle in triangles:
            if len(triangle) != 3:
                raise AssertionError(f"{name}: malformed projected triangle")
            draw.polygon([(round(x * SUPERSAMPLE), round(y * SUPERSAMPLE)) for x, y in triangle], fill=255)
        shadow = union.resize((w, h), Image.Resampling.LANCZOS)
        shadow = shadow.point(lambda value: round(value * SHADOW_ALPHA / 255))
        shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow_layer.putalpha(shadow)
        finished = Image.alpha_composite(shadow_layer, color)
        original_alpha = np.asarray(color.getchannel("A"), dtype=np.float32)
        final_alpha = np.asarray(finished.getchannel("A"), dtype=np.uint8)
        raw_r = np.asarray(raw_mask.getchannel("R"), dtype=np.float32)
        mask_array = np.zeros((h, w, 4), dtype=np.uint8)
        mask_array[:, :, 0] = np.rint(raw_r * original_alpha /
                                     np.maximum(final_alpha.astype(np.float32), 1)).astype(np.uint8)
        ground_y = (1 - item["pivotBottomOrigin"][1]) * h
        rows = np.arange(h, dtype=np.float32)[:, None]
        green = np.clip(np.rint(GREEN_INTERCEPT +
                               GREEN_SLOPE_NATIVE_64 * 64 / opt.ppu * (rows - ground_y)),
                        0, 255).astype(np.uint8)
        mask_array[:, :, 1] = green
        mask_array[:, :, 3] = final_alpha
        mask_array[final_alpha == 0, :] = 0
        final_mask = Image.fromarray(mask_array, "RGBA")
        if finished.getchannel("A").tobytes() != final_mask.getchannel("A").tobytes():
            raise AssertionError(f"{name}: finished alpha mismatch")
        bounds = finished.getchannel("A").getbbox()
        if bounds is None:
            raise AssertionError(f"{name}: empty finished frame")
        if not (bounds[0] > 0 and bounds[1] > 0 and bounds[2] < w and bounds[3] < h):
            raise AssertionError(f"{name}: body or projected shadow reaches the source canvas edge: {bounds}")
        x0, y0, x1, y1 = bounds
        crop_w, crop_h = x1 - x0, y1 - y0
        pivot_world_x = item["pivotBottomOrigin"][0] * w
        pivot_world_y = (1 - item["pivotBottomOrigin"][1]) * h
        cropped_pivot = [(pivot_world_x - x0) / crop_w,
                         1 - (pivot_world_y - y0) / crop_h]
        color_file, mask_file = name + ".png", name + "_m.png"
        finished.crop(bounds).save(target_dir / color_file)
        final_mask.crop(bounds).save(target_dir / mask_file)
        report["frames"].append({
            "key": name, "image": color_file, "mask": mask_file,
            "sourceCanvas": [w, h], "cropBoundsTopOrigin": list(bounds),
            "cropSize": [crop_w, crop_h],
            "originalPivotBottomOrigin": item["pivotBottomOrigin"],
            "croppedPivotBottomOrigin": cropped_pivot,
            "pivotInsideCrop": 0 <= cropped_pivot[0] <= 1 and 0 <= cropped_pivot[1] <= 1,
            "bodyBoundsTopOrigin": list(color.getchannel("A").getbbox()),
            "shadowBoundsTopOrigin": list(shadow.getbbox() or ()),
            "shadowAlphaMax": shadow.getextrema()[1],
            "shadowTriangles": len(triangles),
            "shadowGroups": item["shadowGroups"],
            "teamPixels": int(np.count_nonzero(mask_array[:, :, 0])),
        })
    (target_dir / "frames.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target_dir), "frames": len(report["frames"]),
                      "pivotInsideCrop": [f["pivotInsideCrop"] for f in report["frames"]]}, indent=2))


if __name__ == "__main__":
    main()
