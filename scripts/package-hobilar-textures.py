"""Copy only original Stronghold 2 Hobilar DDS and unedited PNG decodes.

The DDS files are copied byte-for-byte from the user's installed game. PNGs are
straight RGBA decodes: no painting, tinting, masking, cropping or resizing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image


GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2")
DOWNLOAD = Path.home() / "Downloads" / "Hobilar_Vanilla_Textures_2026-09-22"
RELATIVE_TEXTURES = [
    "meshes/units/models/light_cavalry.dds",
    "meshes/units/animals/horse_light_cavalry.dds",
    *(f"meshes/units/animals/horse_light_cavalry_{number}.dds" for number in range(2, 6)),
    "meshes/units/animals/horse_light_cavalry.normalmap.dds",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--output", type=Path, default=DOWNLOAD)
    args = parser.parse_args()
    game = args.game.resolve()
    output = args.output.resolve()
    if output.exists():
        parser.error(f"Refusing to overwrite existing folder: {output}")
    sources = [game / relative for relative in RELATIVE_TEXTURES]
    missing = [str(path) for path in sources if not path.is_file()]
    if missing:
        parser.error("Missing source texture(s): " + ", ".join(missing))

    originals = output / "Original_DDS"
    decodes = output / "Unedited_PNG_Decodes"
    originals.mkdir(parents=True, exist_ok=False)
    decodes.mkdir(parents=True, exist_ok=False)

    records = []
    for source in sources:
        dds = originals / source.name
        png = decodes / f"{source.stem}.png"
        shutil.copy2(source, dds)
        if sha256(dds) != sha256(source):
            raise RuntimeError(f"Original DDS copy differs: {source}")
        with Image.open(source) as image:
            decoded = image.convert("RGBA")
        decoded.save(png)
        records.append({
            "gamePath": str(source),
            "originalDDS": str(dds.relative_to(output)),
            "originalDDSSHA256": sha256(dds),
            "decodedPNG": str(png.relative_to(output)),
            "decodedPNGSHA256": sha256(png),
            "dimensions": list(decoded.size),
            "channels": "RGBA",
        })

    (output / "README.txt").write_text(
        "HOBILAR VANILLA TEXTURES — UNMODIFIED\n\n"
        "Original_DDS contains byte-for-byte copies of the seven installed Stronghold 2 textures.\n"
        "Unedited_PNG_Decodes contains direct RGBA decodes of those exact files. No color,\n"
        "alpha, UV placement or dimensions were edited. No experimental images are included.\n\n"
        "light_cavalry.dds is the 256x256 rider/lance/shield atlas. The five\n"
        "horse_light_cavalry color files are horse variants; the normalmap is separate.\n"
        "The rider atlas alpha is specular information, not transparency or a team-color key.\n"
        "If Photoshop hides part of the rider image, view its RGB channels while editing,\n"
        "and preserve the original alpha. The cross can be painted red for placement;\n"
        "the mod pipeline will later derive a separate team-selection mask from your edit.\n",
        encoding="utf-8",
    )
    (output / "manifest.json").write_text(
        json.dumps({"source": "Installed Stronghold 2", "textures": records}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"folder": str(output), "dds": len(records), "png": len(records)}))


if __name__ == "__main__":
    main()
