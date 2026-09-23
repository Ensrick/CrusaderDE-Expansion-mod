"""Compose 1× exact-phase attack/death strips and measure v2 prop continuity."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("hobilar_v2_review_helper",
                                              HERE / "compose-hobilar-v2-art-proof.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof", type=Path, required=True)
    opt = parser.parse_args()
    folder = opt.proof.resolve()
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["schema"] != "hobilar-v2-art-proof-v1" or len(manifest["rows"]) not in (7, 14):
        raise ValueError("Expected seven death or seven attack plus seven death target poses")
    metrics = []
    for action in ("attack", "death"):
        rows = [row for row in manifest["rows"] if row["label"].startswith(action + "-p")]
        if len(rows) == 0 and len(manifest["rows"]) == 7:
            continue
        if len(rows) != 7:
            raise ValueError(f"Expected seven {action} phases")
        images = []
        for row in rows:
            beauty_path, mask_path = folder / row["color"], folder / row["mask"]
            if sha256(beauty_path) != row["colorSha256"] or sha256(mask_path) != row["maskSha256"]:
                raise AssertionError(f"Changed exact-phase raw render: {row['label']}")
            beauty = Image.open(beauty_path).convert("RGBA")
            mask = Image.open(mask_path).convert("RGBA")
            if beauty.getchannel("A").tobytes() != mask.getchannel("A").tobytes():
                raise AssertionError(f"Beauty/mask alpha differs at {row['label']}")
            images.append(review.tint(beauty, mask, review.PALETTE["red"]))
        bboxes = [image.getchannel("A").getbbox() for image in images]
        crop = (max(0, min(box[0] for box in bboxes) - 8),
                max(0, min(box[1] for box in bboxes) - 8),
                min(512, max(box[2] for box in bboxes) + 8),
                min(512, max(box[3] for box in bboxes) + 8))
        width, height = crop[2] - crop[0], crop[3] - crop[1]
        pad, caption = 8, 42
        sheet = Image.new("RGB", (pad + 7 * (width + pad), height + caption + 2 * pad), (50, 52, 55))
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        for index, (row, image) in enumerate(zip(rows, images)):
            grip = np.array(row["lanceAdjustment"]["gripBefore"])
            tip = np.array(row["lanceAdjustment"]["tipAfter"])
            shaft = tip - grip
            horizontal = np.array((shaft[0], shaft[1]))
            forward_dot = float(-horizontal[1] / max(np.linalg.norm(horizontal), 1e-9))
            min_flag_z = row["flagWorldMinZ"]
            x = pad + index * (width + pad)
            panel = Image.new("RGBA", (width, height), review.BACKGROUND)
            panel.alpha_composite(image.crop(crop))
            sheet.paste(panel.convert("RGB"), (x, pad + caption))
            draw.text((x + 2, pad + 2), row["label"], fill=(245, 245, 245), font=font)
            draw.text((x + 2, pad + 17), f"forward {forward_dot:+.2f}  flagZ {min_flag_z:.0f}",
                      fill=(245, 205, 205) if min_flag_z < 0 else (205, 245, 205), font=font)
            metrics.append({"label": row["label"], "forwardHorizontalDot": round(forward_dot, 5),
                            "lanceTipWorldZ": round(float(tip[2]), 5),
                            "flagMinimumWorldZ": min_flag_z,
                            "lanceCorrectionDegrees": row["lanceAdjustment"]["rotationDegrees"],
                            "flagRootError": row["scaledRootError"]})
        path = folder / f"v2-{action}-continuity-1x.png"
        sheet.save(path)
    result = {"schema": "hobilar-v2-motion-strip-v1", "status": "diagnostic only",
              "sourceManifestSha256": sha256(manifest_path),
              "allPennantVerticesAboveGround": all(row["flagMinimumWorldZ"] >= 0 for row in metrics),
              "rows": metrics}
    (folder / "motion-validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(folder / "motion-validation.json")


if __name__ == "__main__":
    main()
