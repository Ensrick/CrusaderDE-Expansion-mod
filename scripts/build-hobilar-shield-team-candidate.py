"""Build a separate, reversible Hobilar shield-face team-color art candidate.

The donor DDS is read only. Every pixel outside the selected painted face and
all packed specular alpha bytes remain identical to the donor texture.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
UV_PROBE = ROOT / "output/sh2-hobilar/shield-uv-audit-20260922.json"
DEFAULT_OUT = ROOT / "output/sh2-hobilar/shield-team-candidate-20260922"
PALETTE = {"red": (0.800, 0.109, 0.219), "blue": (0.058, 0.572, 0.831)}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def mask_from_source(source: np.ndarray, probe: dict) -> tuple[np.ndarray, np.ndarray]:
    uv_coverage = Image.new("L", (256, 256))
    draw = ImageDraw.Draw(uv_coverage)
    for mesh in probe["meshes"]:
        for face in mesh["faces"]:
            draw.polygon([(u * 256, (1 - v) * 256) for u, v in face["uv"]], fill=255)
    coverage = np.asarray(uv_coverage) > 0
    yy, xx = np.indices((256, 256))
    radius = np.hypot(xx - 82, yy - 124)
    red, green, blue = (source[:, :, i].astype(np.int16) for i in range(3))
    maroon = (red - green >= 16) & (blue - green >= 5) & (red >= 35)
    paint = coverage & (((radius >= 12) & (radius <= 40)) |
                        ((radius >= 7) & (radius < 12) & maroon) |
                        ((radius > 40) & (radius <= 44) & maroon))
    return paint, coverage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--uv-probe", type=Path, default=UV_PROBE)
    args = parser.parse_args()
    out = args.out.resolve()
    uv_probe = args.uv_probe.resolve()
    if out.exists():
        raise FileExistsError(out)
    probe = json.loads(uv_probe.read_text(encoding="utf8"))
    if len(probe["meshes"]) != 1 or len(probe["meshes"][0]["faces"]) != 62:
        raise ValueError("Unexpected donor shield topology")
    donor = Path(probe["texture"])
    base = np.asarray(Image.open(donor).convert("RGBA"), dtype=np.uint8)
    if base.shape != (256, 256, 4):
        raise ValueError("Unexpected donor shield DDS dimensions")
    paint, coverage = mask_from_source(base, probe)
    if not 5500 <= int(paint.sum()) <= 5900:
        raise ValueError(f"Shield face selection changed: {paint.sum()} pixels")
    neutral = base.copy()
    # The red channel contains much of the source face's wood/leather relief;
    # lift it to a broad neutral 88..250 range without flattening highlights.
    shade = np.clip(np.rint(base[:, :, 0].astype(np.float32) * 1.05 + 45), 0, 250).astype(np.uint8)
    neutral[:, :, :3][paint] = np.repeat(shade[paint, None], 3, axis=1)
    if not np.array_equal(neutral[:, :, 3], base[:, :, 3]):
        raise AssertionError("Packed specular alpha changed")
    if not np.array_equal(neutral[~paint], base[~paint]):
        raise AssertionError("Nonpaint atlas pixel changed")
    out.mkdir(parents=True)
    files = {}
    neutral_path = out / "shield-neutral-diffuse.png"
    Image.fromarray(neutral, "RGBA").save(neutral_path)
    files["neutralDiffuse"] = neutral_path
    mask_path = out / "shield-face-uvmask.png"
    Image.fromarray(np.where(paint, 255, 0).astype(np.uint8), "L").save(mask_path)
    files["faceUvMask"] = mask_path
    for team, tint in PALETTE.items():
        variant = neutral.copy()
        tint_rgb = np.asarray(tint, dtype=np.float32)
        variant[:, :, :3][paint] = np.clip(np.rint(
            shade[paint, None].astype(np.float32) * tint_rgb), 0, 255).astype(np.uint8)
        if not np.array_equal(variant[~paint], base[~paint]) or \
           not np.array_equal(variant[:, :, 3], base[:, :, 3]):
            raise AssertionError(f"{team} variant changed metal/other atlas or alpha")
        path = out / f"shield-{team}-preview-diffuse.png"
        Image.fromarray(variant, "RGBA").save(path)
        files[f"{team}PreviewDiffuse"] = path
    rows = [Image.open(path).convert("RGB").crop((24, 62, 140, 185))
            for path in (donor, neutral_path, files["redPreviewDiffuse"],
                         files["bluePreviewDiffuse"])]
    sheet = Image.new("RGB", (928, 246), (110, 110, 110))
    for i, image in enumerate(rows):
        sheet.paste(image.resize((232, 246), Image.Resampling.NEAREST), (i * 232, 0))
    sheet_path = out / "texture-review.png"
    sheet.save(sheet_path)
    files["textureReview"] = sheet_path
    report = {
        "schema": "hobilar-shield-team-candidate-v1",
        "status": "separate offline art candidate; production renderer and sprite atlas unchanged",
        "sourceDds": str(donor), "sourceDdsSha256": sha256(donor),
        "sourceUvProbe": str(uv_probe), "sourceUvProbeSha256": sha256(uv_probe),
        "meshFaces": 62, "uvCoveredPixels": int(coverage.sum()),
        "selectedPaintPixels": int(paint.sum()),
        "nonpaintRgbaBitwisePreserved": True, "packedSpecularAlphaBitwisePreserved": True,
        "neutralShadeFormula": "clip(round(1.05 * sourceRed + 45), 0, 250), repeated RGB on selected face only",
        "previewTint": {key: list(value) for key, value in PALETTE.items()},
        "files": {key: {"path": str(path), "sha256": sha256(path)}
                  for key, path in files.items()},
    }
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"manifest": str(out / "manifest.json"),
                      "paintPixels": int(paint.sum()), "files": list(files)}, indent=2))


if __name__ == "__main__":
    main()
