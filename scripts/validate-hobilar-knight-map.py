"""Validate the offline Hobilar-to-DE-Knight candidate map and optionally expand it.

This is read-only unless --manifest is supplied. It reads local JSON evidence only;
it never launches or contacts the game. Rebuild sprite-name-coverage.json first with
the bundled Python 3.12 UnityPy probe documented in HOBILAR_RUNTIME_ROUTE.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAP = ROOT / "runtime-research/hobilar-knight-atlas-candidate.json"
DEFAULT_COVERAGE = ROOT / "output/native-knight-probe/sprite-name-coverage.json"
DEFAULT_BATCH_PLAN = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"
EXPECTED_FAMILIES = ("move_a", "move_b", "idle", "guard", "attack")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def expand_ranges(ranges: list[list[int]]) -> set[int]:
    return {i for first, last in ranges for i in range(first, last + 1)}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP)
    parser.add_argument("--coverage", type=Path, default=DEFAULT_COVERAGE)
    parser.add_argument("--batch-plan", type=Path, default=DEFAULT_BATCH_PLAN)
    parser.add_argument("--packer-manifest", type=Path,
                        help="Optional future packer manifest to reject nearest-sampled semantic PNGs")
    parser.add_argument("--manifest", type=Path,
                        help="Optional new path for an exhaustive 2,080-entry candidate manifest")
    args = parser.parse_args()
    mapping = read_json(args.map)
    coverage = read_json(args.coverage)
    plan = read_json(args.batch_plan)
    carrier = mapping["carrier"]
    check(mapping["schema"] == "hobilar-knight-atlas-candidate-v1", "Wrong map schema")
    check(plan["schema"] == "hobilar-batch-plan-v1", "Wrong donor batch-plan schema")
    check(carrier["resourcesAssetsSha256"] == coverage["sourceSha256"],
          "Installed resources.assets hash changed")
    check(carrier["normalRanges"] == coverage["normalRanges"],
          "Installed normal Knight sprite ranges changed")
    check(carrier["alternateRanges"] == coverage["alternateRanges"],
          "Installed alternate Knight sprite ranges changed")
    check(coverage["normalCount"] == 1568 and coverage["alternateCount"] == 512,
          "Installed Knight sprite counts changed")
    render_contract = mapping["renderContract"]
    for key in ("evaluateDonorRigAtEveryTargetFraction", "doNotNearestSample16FpsPngs",
                "renderXAsBetweenPhasePose"):
        check(render_contract.get(key) is True, f"Missing direct-render requirement: {key}")

    directions = carrier["nativeFacingToDonorDirection"]
    check(len(directions) == 8 and set(directions) == set(range(8)),
          "Native-to-donor direction map must be a permutation of 0..7")
    # The old Hobilar stills rotate the rig +45 degrees per index. The direct-target
    # renderer rotates its camera/lights +45 degrees instead, reversing screen direction.
    # Native Knight slot 3 faces camera; production donor 0 does too. Native 0's head
    # points right, while production donor 3 points left (confirmed target smoke).
    check(directions == [(i - 3) % 8 for i in range(8)],
          "Candidate direction relation differs from the production camera-orbit silhouette match")

    donor_clips = {entry["name"]: entry for entry in mapping["donorClips"]}
    plan_actions = {entry["name"]: entry for entry in plan["actions"]}
    check(len(donor_clips) == 13 and set(donor_clips) == set(plan_actions),
          "Candidate must account for all 13 donor actions in the proof plan")

    expected = {
        "": expand_ranges(coverage["normalRanges"]),
        "x": expand_ranges(coverage["alternateRanges"]),
    }
    seen: dict[str, dict[int, str]] = {"": {}, "x": {}}
    block_names: set[str] = set()
    block_by_name: dict[str, dict] = {}
    frames: list[dict] = []
    forbidden_batch_source_keys = {
        "semanticFrameKey", "batchFrameKey", "sourcePng", "sourcePngPath",
        "nearestFrameIndex", "nearestSemanticFrame",
    }
    for block in mapping["blocks"]:
        name, first, last = block["name"], block["first"], block["last"]
        suffix = block["suffix"]
        count = block["phaseCount"]
        sampling = block["sampling"]
        clip = block["donorClip"]
        check(name not in block_names, f"Duplicate block name {name}")
        check(not (forbidden_batch_source_keys & set(block)),
              f"{name} references the 16-fps art-QA PNG batch as a target source; "
              "render the donor rig at each target fraction instead")
        block_names.add(name)
        block_by_name[name] = block
        check(suffix in seen, f"Unknown sprite suffix in {name}")
        check(first >= 0 and first % 8 == 0 and (last + 1) % 8 == 0,
              f"Block {name} does not align with eight native facings")
        check(last - first + 1 == count * 8, f"Block {name} phase count is wrong")
        check(sampling in mapping["samplingRules"], f"Unknown sampling rule in {name}")
        check(clip in plan_actions, f"Unknown donor clip in {name}")
        donor = plan_actions[clip]
        check(bool(donor["loop"]) == (sampling != "nonloop_endpoints"),
              f"Sampling rule disagrees with donor loop status in {name}")
        if suffix == "x":
            check(sampling == "loop_midpoint", f"Alternate frame {name} is not a midpoint")
        for index in range(first, last + 1):
            check(index not in seen[suffix],
                  f"Sprite body_knight-{index}{suffix} assigned by two blocks")
            seen[suffix][index] = name
            phase, native_facing = divmod(index - first, 8)
            fraction = ((phase + 0.5) / count if sampling == "loop_midpoint" else
                        phase / count if sampling == "loop_start" else
                        phase / (count - 1))
            frames.append({
                "sprite": f"body_knight-{index}{suffix}",
                "nativeIndex": index, "suffix": suffix, "block": name,
                "nativeParityFamily": block["parity"],
                "phase": phase, "nativeFacing": native_facing,
                "donorDirection": directions[native_facing],
                "donorClip": clip, "donorFraction": round(fraction, 8),
                "donorTimeSeconds": round(fraction * donor["durationSeconds"], 8),
                "renderMethod": "direct_donor_rig_evaluation",
                "assignmentConfidence": block["assignmentConfidence"],
            })

    for suffix, wanted in expected.items():
        actual = set(seen[suffix])
        check(actual == wanted,
              f"{suffix or 'normal'} coverage: missing={sorted(wanted - actual)[:12]} "
              f"extra={sorted(actual - wanted)[:12]}")
    check(len(frames) == coverage["totalKnightSprites"] == 2080,
          "Expanded frame count differs from actual asset count")
    for family in EXPECTED_FAMILIES:
        even, odd = block_by_name.get(f"{family}_even"), block_by_name.get(f"{family}_odd")
        check(even is not None and odd is not None,
              f"Missing one Knight parity family for {family}")
        check(even["donorClip"] == odd["donorClip"],
              f"Hobilar must use one consistent donor action for {family} across parity")
    for family in ("move_a", "move_b"):
        for parity in ("even", "odd"):
            normal = block_by_name[f"{family}_{parity}"]
            alternate = block_by_name[f"{family}_{parity}_x"]
            check((normal["first"], normal["last"], normal["phaseCount"], normal["donorClip"]) ==
                  (alternate["first"], alternate["last"], alternate["phaseCount"],
                   alternate["donorClip"]),
                  f"Movement normal/alternate pairing differs for {family}_{parity}")
    used_clips = {block["donorClip"] for block in mapping["blocks"]}
    check(all(("mapped" == entry["usage"].split(";", 1)[0]) == (name in used_clips)
              for name, entry in donor_clips.items()),
          "Donor clip usage labels disagree with block assignments")
    for exception in mapping["nativeBoundaryExceptions"]:
        first, last = exception["requested"]
        check(set(range(first, last + 1)) <= expected[""],
              f"Boundary exception state {exception['state']} names absent sprites")
        check(exception["requiresQa"] is True, "Boundary exception must require QA")

    frames.sort(key=lambda item: (item["nativeIndex"], item["suffix"]))
    if args.packer_manifest is not None:
        packed = read_json(args.packer_manifest)
        rows = packed["frames"]
        check(len(rows) == len(frames), "Packer manifest does not have 2,080 target frames")
        wanted_by_sprite = {frame["sprite"]: frame for frame in frames}
        check({row["sprite"] for row in rows} == set(wanted_by_sprite),
              "Packer manifest sprite names differ from the installed Knight asset contract")
        for row in rows:
            sprite = row["sprite"]
            check(row.get("renderMethod") == "direct_donor_rig_evaluation",
                  f"{sprite} was not directly rendered at its target donor fraction")
            check(not (forbidden_batch_source_keys & set(row)),
                  f"{sprite} uses a 16-fps semantic-frame key/PNG as its target source")
            wanted = wanted_by_sprite[sprite]
            check(row.get("donorClip") == wanted["donorClip"],
                  f"{sprite} donor action differs from the candidate map")
            check(abs(float(row["donorFraction"]) - wanted["donorFraction"]) < 1e-6,
                  f"{sprite} was evaluated at the wrong donor fraction")
    cadence_gaps = sorted({block["name"] for block in mapping["blocks"]
                           if block["phaseCount"] > plan_actions[block["donorClip"]]["samplesPerFacing"]})
    result = {
        "schema": "hobilar-knight-atlas-expanded-v1",
        "status": mapping["status"],
        "sourceMap": str(args.map.resolve()),
        "sourceMapSha256": hashlib.sha256(args.map.read_bytes()).hexdigest().upper(),
        "normalFrames": len(seen[""]), "alternateFrames": len(seen["x"]),
        "totalFrames": len(frames), "blocks": len(mapping["blocks"]),
        "mappedDonorClips": sorted(used_clips),
        "unmappedDonorClips": sorted(set(donor_clips) - used_clips),
        "renderMethod": "direct_donor_rig_evaluation",
        "qaBatchInsufficientPhaseCountFor": cadence_gaps,
        "qaBatchMissingAllMovementMidpoints": len(seen["x"]),
        "nativeBoundaryExceptions": mapping["nativeBoundaryExceptions"],
        "frames": frames,
    }
    if args.manifest is not None:
        target = args.manifest.resolve()
        check(not target.exists(), f"Manifest path already exists: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {target}")
    print(json.dumps({key: value for key, value in result.items() if key != "frames"}, indent=2))


if __name__ == "__main__":
    main()
