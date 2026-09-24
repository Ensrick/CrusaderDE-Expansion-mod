"""Inventory the owner's installed Crusader 2 castle plans without publishing them.

Run after ``py -3.13 probe_shc2.py`` has produced output/shc2-assets.zip.
The resulting JSON records structure, counts and hashes; it contains no XML.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile


ROOT = Path(__file__).resolve().parents[1]
CASTLE_NAME = re.compile(r"^castles/([^/]+)/([^/]+)\.xml$", re.IGNORECASE)


def read_position(value: str) -> tuple[float, float, float]:
    parts = tuple(float(part) for part in value.split(","))
    if len(parts) != 3:
        raise ValueError(f"Expected three position components: {value!r}")
    return parts


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def describe_layout(name: str, raw: bytes) -> dict:
    root = ET.fromstring(raw)
    if root.tag != "castle":
        raise ValueError(f"{name}: expected <castle>, got <{root.tag}>")
    turns = root.findall("turn")
    building_names: Counter[str] = Counter()
    marker_names: Counter[str] = Counter()
    wall_thicknesses: Counter[str] = Counter()
    positions: list[tuple[float, float, float]] = []
    child_tags: Counter[str] = Counter()
    for turn in turns:
        for child in turn:
            child_tags[child.tag] += 1
            if child.tag == "building":
                building_names[child.attrib["name"]] += 1
                positions.append(read_position(child.attrib["position"]))
            elif child.tag == "marker":
                marker_names[child.attrib["name"]] += 1
                positions.append(read_position(child.attrib["position"]))
            elif child.tag == "wall":
                wall_thicknesses[child.attrib.get("thickness", "unspecified")] += 1
                positions.extend((read_position(child.attrib["start"]),
                                  read_position(child.attrib["end"])))
    bounds = None
    if positions:
        bounds = {
            axis: [min(point[index] for point in positions),
                   max(point[index] for point in positions)]
            for index, axis in enumerate(("x", "y", "z"))
        }
    return {
        "entry": name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "xmlName": root.attrib.get("name"),
        "size": root.attrib.get("size"),
        "turnCount": len(turns),
        "elements": dict(sorted(child_tags.items())),
        "buildings": dict(sorted(building_names.items())),
        "markers": dict(sorted(marker_names.items())),
        "wallThicknesses": dict(sorted(wall_thicknesses.items())),
        "coordinateBounds": bounds,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "output/shc2-assets.zip")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "output/shc2-castle-inventory/manifest.json")
    args = parser.parse_args()
    layouts: list[dict] = []
    lords: dict[str, set[str]] = defaultdict(set)
    all_buildings: Counter[str] = Counter()
    all_markers: Counter[str] = Counter()
    all_tags: Counter[str] = Counter()
    with zipfile.ZipFile(args.archive) as archive:
        for name in sorted(archive.namelist()):
            match = CASTLE_NAME.fullmatch(name)
            if not match:
                continue
            bank, filename = match.groups()
            layout = describe_layout(name, archive.read(name))
            layout["bank"] = bank
            layout["filename"] = filename
            suffix = next((size for size in ("_very_large", "_medium", "_large",
                                            "_small", "_tiny") if filename.endswith(size)), None)
            if suffix is None:
                raise ValueError(f"Unrecognized castle size in {name}")
            lord = filename[:-len(suffix)]
            layout["lord"] = lord
            lords[lord].add(bank)
            all_buildings.update(layout["buildings"])
            all_markers.update(layout["markers"])
            all_tags.update(layout["elements"])
            layouts.append(layout)
    if not layouts:
        raise RuntimeError(f"No Crusader 2 castle XML found in {args.archive}")
    manifest = {
        "schemaVersion": 1,
        "sourceArchive": str(args.archive.resolve()),
        "sourceArchiveSha256": hash_file(args.archive),
        "layoutCount": len(layouts),
        "lordBanks": {name: sorted(banks) for name, banks in sorted(lords.items())},
        "elements": dict(sorted(all_tags.items())),
        "buildings": dict(sorted(all_buildings.items())),
        "markers": dict(sorted(all_markers.items())),
        "layouts": layouts,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(layouts)} castle plans, {len(lords)} lords; wrote {args.output}")


if __name__ == "__main__":
    main()
