"""Decode the installed SC2 Men-at-Arms texture into an immutable local art source.

This offline step preserves the original DDS files and the diffuse's RGBA decode.
The diffuse alpha has game-specific semantics and is displayed separately; it is
not assumed to be transparency or a final Crusader DE team-colour mask.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2")
DEFAULT_OUTPUT = ROOT / "output/shc2-men-at-arms/2d-sources-v1"
DIFFUSE = "textures/characters/man_of_arms/man_of_arms.colour.dds"
NORMALS = "textures/characters/man_of_arms/man_of_arms.normals.dds"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args()
    archive_path = options.game.resolve() / "assets/textures.ultrahigh.pak"
    output = options.output.resolve()
    if output.exists():
        parser.error(f"Refusing to overwrite source candidate: {output}")
    if not archive_path.is_file():
        parser.error(f"Missing installed SC2 texture archive: {archive_path}")

    with ZipFile(archive_path) as archive:
        for member in (DIFFUSE, NORMALS):
            if member not in archive.namelist():
                parser.error(f"Missing archive member: {member}")
        payloads = {member: archive.read(member) for member in (DIFFUSE, NORMALS)}
        archive_entries = {member: {"crc32": f"{archive.getinfo(member).CRC:08X}",
                                    "uncompressedBytes": archive.getinfo(member).file_size}
                           for member in (DIFFUSE, NORMALS)}

    output.mkdir(parents=True, exist_ok=False)
    saved = {}
    for member, payload in payloads.items():
        path = output / Path(member).name
        path.write_bytes(payload)
        saved[member] = {"path": str(path), "sha256": sha256(path),
                         **archive_entries[member]}

    diffuse_path = output / Path(DIFFUSE).name
    with Image.open(diffuse_path) as source:
        diffuse = source.convert("RGBA")
    if diffuse.size != (1024, 1024):
        raise ValueError(f"Unexpected ultrahigh diffuse dimensions: {diffuse.size}")
    decoded_path = output / "man_of_arms-unaltered-decode.png"
    diffuse.save(decoded_path)
    with Image.open(decoded_path) as check:
        if check.mode != "RGBA" or check.size != diffuse.size or check.tobytes() != diffuse.tobytes():
            raise AssertionError("Saved PNG differs from DDS decode")

    rgb = diffuse.convert("RGB")
    alpha = diffuse.getchannel("A")
    sheet = Image.new("RGB", (2048, 1060), (38, 38, 38))
    sheet.paste(rgb, (0, 36))
    sheet.paste(alpha.convert("RGB"), (1024, 36))
    labels = ImageDraw.Draw(sheet)
    labels.text((8, 10), "Original diffuse RGB (UV art)", fill="white")
    labels.text((1032, 10), "Original diffuse alpha (meaning not yet mapped)", fill="white")
    contact_path = output / "man_of_arms-rgb-alpha-contact.png"
    sheet.save(contact_path)

    alpha_bytes = alpha.tobytes()
    manifest = {
        "schema": "sc2-man-of-arms-2d-source-v1",
        "status": "unaltered local donor decode; no white torso, cross, team mask or shield authored",
        "sourceArchive": str(archive_path),
        "sourceArchiveSha256": sha256(archive_path),
        "archiveMembers": saved,
        "decodedDiffuse": {"path": str(decoded_path), "sha256": sha256(decoded_path),
                           "mode": "RGBA", "dimensions": [1024, 1024],
                           "alphaMin": min(alpha_bytes), "alphaMax": max(alpha_bytes),
                           "alphaUniqueValues": len(set(alpha_bytes))},
        "contact": {"path": str(contact_path), "sha256": sha256(contact_path)},
        "pillowVersion": pillow_version,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "manifest": str(manifest_path),
                      "diffuseSha256": manifest["decodedDiffuse"]["sha256"],
                      "alphaUniqueValues": manifest["decodedDiffuse"]["alphaUniqueValues"]}, indent=2))


if __name__ == "__main__":
    main()
