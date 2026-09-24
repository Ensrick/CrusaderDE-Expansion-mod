#!/usr/bin/env python3
"""Summarize one installed SHC2 lord's AI definition without exporting donor XML.

The archive is the locally decoded, git-ignored assets.v ZIP made by probe_shc2.py.
This script only reads that archive and writes a normalized JSON report to stdout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile


DEFAULT_ARCHIVE = Path(__file__).resolve().parents[1] / "output" / "shc2-assets.zip"
SOURCE_MEMBER = "definitions/ai.xml"


def words(element: ET.Element | None) -> list[str]:
    if element is None:
        return []
    return [part.strip() for part in (element.text or "").split(",") if part.strip()]


def child_attributes(parent: ET.Element, tag: str, child_tag: str) -> list[dict[str, str]]:
    container = parent.find(tag)
    return [dict(child.attrib) for child in container.findall(child_tag)] if container is not None else []


def attributes(parent: ET.Element, tag: str) -> dict[str, str]:
    element = parent.find(tag)
    return dict(element.attrib) if element is not None else {}


def value(parent: ET.Element, tag: str) -> str | None:
    element = parent.find(tag)
    return (element.text or "").strip() if element is not None else None


def report(archive: Path, lord_name: str) -> dict[str, object]:
    hasher = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    digest = hasher.hexdigest()
    with ZipFile(archive) as zip_file:
        root = ET.fromstring(zip_file.read(SOURCE_MEMBER))
    matches = [lord for lord in root.findall("ai") if lord.attrib.get("name", "").casefold() == lord_name.casefold()]
    if len(matches) != 1:
        available = ", ".join(sorted(lord.attrib.get("name", "?") for lord in root.findall("ai")))
        raise ValueError(f"Expected one lord named {lord_name!r}; found {len(matches)}. Available: {available}")
    lord = matches[0]

    troop_groups = [
        {"settings": dict(group.attrib), "troops": words(group)}
        for group in lord.findall("troop_groups/group")
    ]
    starting_troops = [
        {"level": entry.attrib.get("level"), "troops": words(entry)}
        for entry in lord.findall("starting_troops_settings/starting_troops_setting")
    ]
    return {
        "source": {"archive": str(archive), "archive_sha256": digest, "member": SOURCE_MEMBER},
        "lord": dict(lord.attrib),
        "castles": [entry.attrib.get("name") for entry in lord.findall("castle_list/castle")],
        "economy": {
            "build_timing": attributes(lord, "build_timing"),
            "uses_religion": value(lord, "uses_religion"),
            "uses_ale": value(lord, "uses_ale"),
            "target_population": value(lord, "target_population"),
            "popularity_levels": attributes(lord, "popularity_levels"),
            "treasury": attributes(lord, "treasury"),
            "building_limits": child_attributes(lord, "building_limits", "building_limit"),
            "building_order": [
                {"building": (entry.text or "").strip(), **entry.attrib}
                for entry in lord.findall("building_types/building_type")
            ],
            "trade_thresholds": child_attributes(lord, "trade_thresholds_list", "trade_threshold"),
            "goods_cost_multipliers": child_attributes(lord, "goods_cost_multipliers", "goods_cost_multiplier"),
        },
        "combat": {
            "troop_params": attributes(lord, "troop_params"),
            "troop_groups": troop_groups,
            "harass_params": [dict(entry.attrib) for entry in lord.findall("harass_params")],
            "siege_params": attributes(lord, "siege_params"),
            "siege_equipment": {
                "settings": attributes(lord, "siege_equipment"),
                "machines": words(lord.find("siege_equipment")),
            },
            "harass_targeting_strategy": words(lord.find("harass_targeting_strategy")),
            "targeting_strategy": words(lord.find("targeting_strategy")),
            "village_capture_force": {
                "settings": attributes(lord, "village_capture_force"),
                "troops": words(lord.find("village_capture_force")),
            },
            "emergency_force": {
                "settings": attributes(lord, "emergency_force"),
                "troops": words(lord.find("emergency_force")),
            },
            "starting_troops": starting_troops,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--lord", default="Templar")
    args = parser.parse_args()
    print(json.dumps(report(args.archive, args.lord), indent=2))


if __name__ == "__main__":
    main()
