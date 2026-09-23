"""Stage the author's downloaded CC BY arming sword for local Men-at-Arms art work.

No FBX or source texture is altered or committed. The manifest pins the supplied
ZIP and its exact members for Claude's later scale/geometry/sheath assessment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ZIP = Path.home() / "Downloads/arming-sword-241012.zip"
DEFAULT_OUTPUT = ROOT / "output/shc2-men-at-arms/sword-source-v1"
MODEL_URL = "https://sketchfab.com/3d-models/arming-sword-241012-662316616b8045ba8157146acfc217cb"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
EXPECTED = (
    "source/arming sword 241012.fbx",
    "textures/FabricLeatherBlack001_NRM_4K.jpg",
    "textures/MetalStainlessSteelBrushedWorn004_COL_4K_M.jpg",
    "textures/MetalStainlessSteelBrushedWorn004_METALNES.jpg",
    "textures/MetalStainlessSteelBrushedWorn004_ROUGHNES.jpg",
    "textures/FabricLeatherBlack001_GLOSS_4K.jpg",
    "textures/FabricLeatherBlack001_COL_4K.jpg",
    "textures/MetalStainlessSteelBrushedWorn004_NRM16_4K.jpg",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args()
    source_zip, output = options.zip.resolve(), options.output.resolve()
    if not source_zip.is_file():
        parser.error(f"Missing user-supplied ZIP: {source_zip}")
    if output.exists():
        parser.error(f"Refusing to overwrite immutable candidate: {output}")

    with ZipFile(source_zip) as archive:
        members = archive.namelist()
        if set(members) != set(EXPECTED) or len(members) != len(EXPECTED):
            raise ValueError("Unexpected ZIP members; review the download before extraction")
        payloads = {member: archive.read(member) for member in EXPECTED}

    output.mkdir(parents=True, exist_ok=False)
    records = {}
    for member, payload in payloads.items():
        target = output / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        records[member] = {"path": str(target), "bytes": target.stat().st_size,
                           "sha256": sha256(target)}

    report = {
        "schema": "men-at-arms-arming-sword-source-v1",
        "status": "unaltered local source candidate; not fitted, sheathed, rendered or installed",
        "sourceZip": {"path": str(source_zip), "sha256": sha256(source_zip)},
        "modelTitle": "Arming Sword 241012",
        "creator": "leeeck",
        "sourceUrl": MODEL_URL,
        "licenseLabelOnModelPage": "CC Attribution",
        "licenseReference": LICENSE_URL,
        "attributionDraft": "Arming Sword 241012 by leeeck, via Sketchfab, CC BY 4.0; adapted for the Stronghold Crusader DE Men-at-Arms mod (describe final changes when made).",
        "archiveIncludesLicenseFile": False,
        "sheathGeometry": "unverified; ZIP has no separately named sheath asset",
        "members": records,
    }
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "manifest": str(manifest),
                      "zipSha256": report["sourceZip"]["sha256"]}, indent=2))


if __name__ == "__main__":
    main()
