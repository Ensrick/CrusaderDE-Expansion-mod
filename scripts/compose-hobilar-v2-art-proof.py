"""Validate bounded Hobilar v2 raw renders and make a 1× team-color review sheet.

Red/blue tint here is a diagnostic approximation of DE's team shader. The
raw neutral beauty and raw mask files remain the authoritative art outputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


PALETTE = {"red": np.array([190, 42, 45], dtype=np.float32),
           "blue": np.array([55, 95, 210], dtype=np.float32)}
BACKGROUND = (98, 101, 106, 255)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tint(base: Image.Image, mask: Image.Image, color: np.ndarray) -> Image.Image:
    original = np.asarray(base.convert("RGBA"), dtype=np.uint8)
    raw = np.asarray(mask.convert("RGBA"), dtype=np.uint8)
    amount = raw[:, :, 0:1].astype(np.float32) / 255
    brightness = (original[:, :, :3].astype(np.float32) @
                  np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[:, :, None] / 255
    result = original.copy()
    target = np.clip(color[None, None, :] * brightness, 0, 255)
    result[:, :, :3] = np.rint(original[:, :, :3] * (1 - amount) + target * amount).astype(np.uint8)
    return Image.fromarray(result, "RGBA")


def flag_bbox(bounds: list, size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    (left, bottom), (right, top) = bounds
    x0, x1 = round(left * w), round(right * w)
    y0, y1 = round((1 - top) * h), round((1 - bottom) * h)
    return max(0, x0), max(0, y0), min(w, x1), min(h, y1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof", type=Path, required=True)
    opt = parser.parse_args()
    folder = opt.proof.resolve()
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["schema"] != "hobilar-v2-art-proof-v1":
        raise ValueError("Expected a bounded v2 proof manifest")
    loaded = []
    report = []
    for row in manifest["rows"]:
        color_path, mask_path = folder / row["color"], folder / row["mask"]
        if sha256(color_path) != row["colorSha256"] or sha256(mask_path) != row["maskSha256"]:
            raise AssertionError(f"Changed raw render: {row['label']}")
        base = Image.open(color_path).convert("RGBA")
        mask = Image.open(mask_path).convert("RGBA")
        if base.size != mask.size or base.getchannel("A").tobytes() != mask.getchannel("A").tobytes():
            raise AssertionError(f"Beauty/mask alpha mismatch: {row['label']}")
        rgba = np.asarray(mask, dtype=np.uint8)
        if np.any(rgba[:, :, 1:3]):
            raise AssertionError(f"Raw G/B not zero: {row['label']}")
        x0, y0, x1, y1 = flag_bbox(row["flagProjectedBounds"], base.size)
        if x0 >= x1 or y0 >= y1:
            raise AssertionError(f"Empty projected flag: {row['label']}")
        flag_region = rgba[y0:y1, x0:x1, 0]
        colored_pixels = int(np.count_nonzero(flag_region > 64))
        flag_alpha = int(np.count_nonzero(rgba[y0:y1, x0:x1, 3] > 64))
        if colored_pixels < 3:
            raise AssertionError(f"Pennant cross disappears at original 1× render: {row['label']}")
        report.append({"label": row["label"], "rawAlphaExact": True, "rawGreenBlueZero": True,
                       "flagProjectedBoundsPx": [x0, y0, x1, y1],
                       "teamPixelsAbove64InFlagBounds": colored_pixels,
                       "opaquePixelsInFlagBounds": flag_alpha,
                       "flagTeamCoverageDiagnostic": round(colored_pixels / max(flag_alpha, 1), 4)})
        loaded.append((row, base, mask))
    # Preserve the render's pixel scale throughout. A shared union crop makes
    # pose and cloth-size comparisons honest across the five target phases.
    bounds = [base.getchannel("A").getbbox() for _, base, _ in loaded]
    crop = (max(0, min(item[0] for item in bounds) - 12),
            max(0, min(item[1] for item in bounds) - 12),
            min(loaded[0][1].width, max(item[2] for item in bounds) + 12),
            min(loaded[0][1].height, max(item[3] for item in bounds) + 12))
    cw, ch = crop[2] - crop[0], crop[3] - crop[1]
    margin, label_height = 12, 30
    sheet = Image.new("RGBA", (margin + 3 * (cw + margin), margin + len(loaded) * (ch + label_height + margin)),
                      (52, 55, 60, 255))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for row_index, (row, base, mask) in enumerate(loaded):
        variants = [("neutral", base), ("red diagnostic", tint(base, mask, PALETTE["red"])),
                    ("blue diagnostic", tint(base, mask, PALETTE["blue"]))]
        for column, (caption, image) in enumerate(variants):
            x = margin + column * (cw + margin)
            y = margin + row_index * (ch + label_height + margin)
            card = Image.new("RGBA", (cw, ch), BACKGROUND)
            card.alpha_composite(image.crop(crop))
            sheet.alpha_composite(card, (x, y + label_height))
            draw.text((x + 3, y + 6), f"{row['label']} · {caption}", fill=(236, 236, 236), font=font)
    image_path = folder / "v2-team-review-1x.png"
    sheet.convert("RGB").save(image_path)
    validation = {"schema": "hobilar-v2-art-proof-validation-v1", "status": "PASS",
                  "rawManifestSha256": sha256(manifest_path),
                  "teamPreview": {"path": str(image_path), "sha256": sha256(image_path),
                                  "pixelScale": 1, "syntheticTintOnly": True},
                  "rows": report}
    path = folder / "validation.json"
    path.write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
