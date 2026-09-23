"""Stage the author's CGTrader kite-shield files as immutable local source art.

Only the 1K PBR textures needed for an initial UV paint are extracted. Original
FBX/OBJ and the full ZIP remain local; no donor/source art enters Git.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOWNLOADS = Path.home() / "Downloads"
DEFAULT_OUTPUT = ROOT / "output/shc2-men-at-arms/shield-source-v1"
SOURCE_URL = "https://www.cgtrader.com/free-3d-models/military/armor/wankel-coffin-kite-medieval-shields"
TERMS_URL = "https://www.cgtrader.com/pages/terms-and-conditions"
BASE = "PBR_Textures_kite/1K/"
MAPS = (
    "Kite_shield_low_Kite_Shield_BaseColor.tga",
    "Kite_shield_low_Kite_Shield_Height.tga",
    "Kite_shield_low_Kite_Shield_Metallic.tga",
    "Kite_shield_low_Kite_Shield_Normal.tga",
    "Kite_shield_low_Kite_Shield_Roughness.tga",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=DEFAULT_DOWNLOADS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args()
    downloads, output = options.downloads.resolve(), options.output.resolve()
    fbx = downloads / "Kite_Shield_FBX.fbx"
    obj = downloads / "Kite_Shield_OBJ.obj"
    textures = downloads / "PBR_Textures_kite.zip"
    for path in (fbx, obj, textures):
        if not path.is_file():
            parser.error(f"Missing user-supplied shield source: {path}")
    if output.exists():
        parser.error(f"Refusing to overwrite immutable candidate: {output}")

    obj_text = obj.read_text(encoding="utf-8", errors="replace")
    vertices = sum(line.startswith("v ") for line in obj_text.splitlines())
    faces = sum(line.startswith("f ") for line in obj_text.splitlines())
    if (vertices, faces) != (767, 1172):
        raise ValueError(f"Unexpected kite geometry: {vertices} vertices, {faces} faces")
    with ZipFile(textures) as archive:
        for name in MAPS:
            if BASE + name not in archive.namelist():
                raise ValueError(f"Missing shield PBR map: {BASE + name}")
        payloads = {name: archive.read(BASE + name) for name in MAPS}

    output.mkdir(parents=True, exist_ok=False)
    model_records = {}
    for source in (fbx, obj):
        target = output / source.name
        target.write_bytes(source.read_bytes())
        model_records[source.name] = {"path": str(target), "bytes": target.stat().st_size,
                                      "sha256": sha256(target)}
    map_records = {}
    for name, payload in payloads.items():
        target = output / "1K" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        with Image.open(target) as image:
            dimensions, mode = list(image.size), image.mode
        if dimensions != [1024, 1024]:
            raise ValueError(f"Unexpected shield map dimensions: {target}: {dimensions}")
        map_records[name] = {"path": str(target), "sha256": sha256(target),
                             "dimensions": dimensions, "mode": mode}

    report = {
        "schema": "men-at-arms-kite-shield-source-v1",
        "status": "unaltered optional shield source; not fitted, repainted, rendered or installed",
        "sourceIdentification": "CGTrader listing's Kite geometry matches OBJ exactly: 767 vertices, 1,172 triangles",
        "modelTitle": "Wankel Coffin Kite medieval shields (Kite variant)",
        "creator": "bucklerowe",
        "sourceUrl": SOURCE_URL,
        "licenseOnListing": "Royalty Free License (no AI)",
        "licenseTerms": TERMS_URL,
        "licenseNotes": "Record source and creator in credits; do not redistribute raw source; do not use the model for machine-learning training. Final 2.5D in-game sprites are an incorporated use to check against current terms before release.",
        "downloadPaths": {"fbx": str(fbx), "obj": str(obj), "texturesZip": str(textures)},
        "downloadsSha256": {path.name: sha256(path) for path in (fbx, obj, textures)},
        "objGeometry": {"vertices": vertices, "faces": faces},
        "stagedModels": model_records,
        "staged1kMaps": map_records,
    }
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "manifest": str(manifest),
                      "creator": report["creator"], "license": report["licenseOnListing"]}, indent=2))


if __name__ == "__main__":
    main()
