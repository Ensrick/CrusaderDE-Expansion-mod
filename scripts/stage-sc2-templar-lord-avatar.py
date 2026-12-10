#!/usr/bin/env python3
"""Stage a faithful 144px DE avatar candidate from the installed SC2 portrait.

Reads the local decoded SC2 assets ZIP and writes ignored output only. The
resample uses premultiplied alpha to avoid white halos around the portrait.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "interface/help/images/lord_templar.dds"
DEFAULT_ARCHIVE = ROOT / "output" / "shc2-assets.zip"
DEFAULT_OUTPUT = ROOT / "output" / "sc2-templar-lord-media" / "avatar-candidate-v1"


def digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true", help="Overwrite only this candidate's own files")
    args = parser.parse_args()

    target_dir = args.output_dir.resolve()
    avatar_path = target_dir / "Avatar.png"
    original_path = target_dir / "source-128.png"
    preview_path = target_dir / "preview-on-dark.png"
    manifest_path = target_dir / "manifest.json"
    targets = (avatar_path, original_path, preview_path, manifest_path)
    if not args.force and any(path.exists() for path in targets):
        parser.error("Candidate already exists; choose a new output directory or use --force")

    with ZipFile(args.archive.resolve()) as archive:
        source_bytes = archive.read(SOURCE)
    with Image.open(BytesIO(source_bytes)) as source:
        source.load()
        if source.size != (128, 128):
            raise ValueError(f"Unexpected SC2 Templar portrait size: {source.size}")
        original = source.convert("RGBA")

    # Pillow's RGBa mode stores premultiplied colour. Resize in that mode so
    # fully transparent source RGB cannot contaminate new edge pixels.
    avatar = original.convert("RGBa").resize((144, 144), Image.Resampling.LANCZOS).convert("RGBA")
    target_dir.mkdir(parents=True, exist_ok=True)
    original.save(original_path, optimize=True)
    avatar.save(avatar_path, optimize=True)
    background = Image.new("RGBA", avatar.size, (27, 30, 35, 255))
    preview = Image.alpha_composite(background, avatar).convert("RGB")
    preview.save(preview_path, optimize=True)

    files = {path.name: {"sha256": digest(path.read_bytes()), "bytes": path.stat().st_size}
             for path in (original_path, avatar_path, preview_path)}
    manifest = {
        "purpose": "Local, unapproved DE-size avatar candidate from original SC2 Templar portrait",
        "archive": str(args.archive.resolve()),
        "sourceEntry": SOURCE,
        "sourceSha256": digest(source_bytes),
        "sourceSize": [128, 128],
        "outputSize": [144, 144],
        "processing": "Pillow RGBa premultiplied-alpha Lanczos resize; no generated content",
        "files": files,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
