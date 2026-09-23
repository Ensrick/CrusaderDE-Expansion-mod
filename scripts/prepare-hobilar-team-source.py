"""Derive neutral Hobilar torso diffuse and UV cross-selection from user art.

The artist's red cross is a placement guide. SHCDE needs neutral shaded RGB plus
a separate red-channel team mask. Front/back torso polygons share UVs, so the
renderer must apply the selection only to front-facing torso faces. The SH2
source alpha is specular data and remains untouched here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, binary_fill_holes, gaussian_filter, label


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True, help="Native 256x256 RGBA atlas")
    parser.add_argument("--out-dir", type=Path, required=True)
    opt = parser.parse_args()
    source = opt.source.resolve()
    out = opt.out_dir.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if out.exists():
        raise FileExistsError(out)

    source_rgba = np.asarray(Image.open(source).convert("RGBA"), dtype=np.uint8)
    if source_rgba.shape != (256, 256, 4):
        raise ValueError(f"Expected 256x256 RGBA atlas, got {source_rgba.shape}")
    rgb = source_rgba[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    yy, xx = np.indices(red.shape)

    # Restrict connected-component search to the actual rider chest island.
    # The rest of the atlas includes skin, a shield and red-brown tack.
    torso = (xx >= 120) & (xx < 255) & (yy < 151)
    red_seed = torso & (red > green * 1.35) & (red > blue * 1.35)
    red_seed &= (red - green > 18) & (red > 40)
    components, count = label(red_seed)
    if count == 0:
        raise ValueError("No red cross component found")
    sizes = np.bincount(components.ravel())
    sizes[0] = 0
    selected = components == int(sizes.argmax())
    if not 3500 <= int(selected.sum()) <= 6000:
        raise ValueError(f"Unexpected cross selection size: {int(selected.sum())}")
    selected = binary_fill_holes(binary_closing(selected, iterations=1))
    coverage = np.clip(gaussian_filter(selected.astype(np.float32), sigma=0.38), 0, 1)
    coverage *= torso
    mask = np.rint(coverage * 255).astype(np.uint8)

    # Map the red channel's original fold relief into the neighboring ivory
    # cloth's observed range; the mask later supplies the player's hue.
    neutral = np.clip(red * 1.45 + 13, 0, 253)
    neutral_rgb = np.stack((neutral + 2, neutral + 1, neutral - 2), axis=-1)
    amount = coverage[:, :, None]
    result = source_rgba.copy()
    result[:, :, :3] = np.rint(
        np.clip(rgb * (1 - amount) + neutral_rgb * amount, 0, 255)
    ).astype(np.uint8)
    if not np.array_equal(result[:, :, 3], source_rgba[:, :, 3]):
        raise AssertionError("Source specular alpha changed")

    out.mkdir(parents=True)
    diffuse_path = out / "hobilar-neutral-diffuse.png"
    mask_path = out / "hobilar-front-cross-uvmask.png"
    Image.fromarray(result, "RGBA").save(diffuse_path)
    Image.fromarray(mask, "L").save(mask_path)
    ys, xs = np.where(mask > 0)
    manifest = {
        "source": str(source),
        "sourceSha256": sha256(source),
        "diffuse": diffuse_path.name,
        "diffuseSha256": sha256(diffuse_path),
        "mask": mask_path.name,
        "maskSha256": sha256(mask_path),
        "crossPixels": int((mask > 0).sum()),
        "crossBoundingBoxInclusive": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "alphaPreserved": True,
        "maskApplication": "front-facing torso only; back-facing torso zero; flag separate mesh selection",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
