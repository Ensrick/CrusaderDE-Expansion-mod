"""Prepare an edited Hobilar atlas for the headless GR2 preview renderer.

Artist edits can be larger than the native 256x256 atlas and may arrive as JPG.
The game donor's alpha is specular data, so restore it after resizing RGB.
This is a non-destructive preview step; the supplied source is never changed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2"
    r"\meshes\units\models\light_cavalry.dds"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    target = args.out.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if not ORIGINAL.is_file():
        raise FileNotFoundError(ORIGINAL)
    if target.exists():
        raise FileExistsError(target)

    with Image.open(source) as artist_image, Image.open(ORIGINAL) as donor_image:
        artist_rgb = artist_image.convert("RGB")
        donor_alpha = donor_image.convert("RGBA").getchannel("A")
    original_size = artist_rgb.size
    if original_size[0] != original_size[1]:
        raise ValueError(f"Expected a square atlas, got {original_size}")
    if artist_rgb.size != donor_alpha.size:
        artist_rgb = artist_rgb.resize(donor_alpha.size, Image.Resampling.LANCZOS)

    prepared = artist_rgb.convert("RGBA")
    prepared.putalpha(donor_alpha)
    target.parent.mkdir(parents=True, exist_ok=True)
    prepared.save(target)
    target.with_suffix(".json").write_text(
        json.dumps(
            {
                "source": str(source),
                "sourceSha256": sha256(source),
                "sourceDimensions": original_size,
                "originalDDS": str(ORIGINAL),
                "originalDDSSha256": sha256(ORIGINAL),
                "output": str(target),
                "outputSha256": sha256(target),
                "outputDimensions": prepared.size,
                "resample": "LANCZOS" if original_size != prepared.size else "none",
                "alpha": "restored from original DDS specular channel",
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(target)


if __name__ == "__main__":
    main()
