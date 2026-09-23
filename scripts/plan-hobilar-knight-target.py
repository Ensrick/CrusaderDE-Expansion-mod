"""Expand the verified native Knight map into direct-evaluation Hobilar targets.

Reads the candidate map, its exhaustive validator expansion, the 13-action
donor batch plan, and the referenced motion proof. Writes a new JSON plan only;
does not render, launch the game, sample semantic PNGs, or modify game files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAP = ROOT / "runtime-research/hobilar-knight-atlas-candidate.json"
DEFAULT_EXPANDED = ROOT / "output/sh2-hobilar/knight-atlas-candidate-manifest-20260922-direct.json"
DEFAULT_BATCH = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"
EXPECTED_FRAMES = 2080
FORBIDDEN_SOURCE_FIELDS = {
    "semanticFrameKey", "batchFrameKey", "sourcePng", "sourcePngPath",
    "nearestFrameIndex", "nearestSemanticFrame", "sampleIndex",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def phase_fraction(phase: int, count: int, sampling: str) -> Fraction:
    if sampling == "loop_start":
        return Fraction(phase, count)
    if sampling == "loop_midpoint":
        return Fraction(2 * phase + 1, 2 * count)
    if sampling == "nonloop_endpoints":
        return Fraction(phase, count - 1)
    raise ValueError(f"Unknown sampling rule: {sampling}")


def source_frame(span: list[float], fraction: Fraction) -> float:
    start, end = map(float, span)
    require(end > start, f"Invalid donor source range: {span}")
    require(0 <= fraction <= 1, f"Invalid donor source fraction: {fraction}")
    return start + float(fraction) * (end - start)


def local_sources(batch: dict, proof: dict) -> tuple[dict, dict]:
    actions = {row["name"]: row for row in batch["actions"]}
    proof_actions = {row["riderClip"]: row for row in proof["actions"]}
    require(len(actions) == len(proof_actions) == 13 and set(actions) == set(proof_actions),
            "Batch plan and donor motion proof must agree on all 13 actions")
    source_files: dict[str, dict] = {}
    hashes: dict[str, str] = {}
    for name, action in actions.items():
        proof_action = proof_actions[name]
        require((action["horseClip"], action["flagClip"]) ==
                (proof_action["horseClip"], proof_action["flagClip"]),
                f"Donor clip pairing changed for {name}")
        require(action["sourceDurationSeconds"] ==
                {kind: proof_action["source"][kind]["durationSeconds"]
                 for kind in ("rider", "horse", "flag")},
                f"Donor source durations changed for {name}")
        files = {
            "rider": Path(batch["geometry"]["rider"]).parent.parent / "animations/soldier" / f"{name}.GR2",
            "horse": Path(batch["geometry"]["horse"]).parent / f"{action['horseClip']}.GR2",
            "flag": Path(batch["geometry"]["lance"]).parent / f"{action['flagClip']}.GR2",
        }
        source_files[name] = {}
        for kind, path in files.items():
            require(path.is_file(), f"Missing {kind} donor source: {path}")
            key = str(path.resolve())
            if key not in hashes:
                hashes[key] = sha256(path)
            source_files[name][kind] = {"path": key, "sha256": hashes[key]}
    return source_files, hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP)
    parser.add_argument("--expanded", type=Path, default=DEFAULT_EXPANDED,
                        help="Fresh 2,080-row output of validate-hobilar-knight-map.py --manifest")
    parser.add_argument("--batch-plan", type=Path, default=DEFAULT_BATCH)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    map_path, expanded_path, batch_path = (path.resolve() for path in
                                          (args.map, args.expanded, args.batch_plan))
    out = args.out.resolve()
    require(not out.exists(), f"Refusing to overwrite target plan: {out}")
    mapping, expanded, batch = (load(path) for path in (map_path, expanded_path, batch_path))
    require(mapping["schema"] == "hobilar-knight-atlas-candidate-v1", "Wrong candidate map schema")
    require(expanded["schema"] == "hobilar-knight-atlas-expanded-v1", "Wrong expanded map schema")
    require(batch["schema"] == "hobilar-batch-plan-v1", "Wrong donor batch-plan schema")
    require(expanded["sourceMapSha256"] == sha256(map_path), "Expanded map is stale")
    require(expanded["totalFrames"] == len(expanded["frames"]) == EXPECTED_FRAMES,
            "Expected exactly 2,080 validator-expanded targets")
    require((expanded["normalFrames"], expanded["alternateFrames"]) == (1568, 512),
            "Normal/x target counts changed")
    contract = mapping["renderContract"]
    require(all(contract.get(k) is True for k in
                ("evaluateDonorRigAtEveryTargetFraction", "doNotNearestSample16FpsPngs",
                 "renderXAsBetweenPhasePose")), "Direct-render contract is incomplete")
    require(expanded["renderMethod"] == "direct_donor_rig_evaluation",
            "Validator expansion permits a semantic-PNG source")
    proof_path = Path(batch["sourceMotionProof"]).resolve()
    require(sha256(proof_path) == batch["sourceMotionProofSha256"].upper(),
            "Donor motion proof changed after batch planning")
    proof = load(proof_path)
    actions = {row["name"]: row for row in batch["actions"]}
    blocks = {row["name"]: row for row in mapping["blocks"]}
    source_files, _ = local_sources(batch, proof)
    geometry = {}
    for kind, path_string in batch["geometry"].items():
        path = Path(path_string).resolve()
        require(path.is_file(), f"Missing donor geometry: {path}")
        geometry[kind] = {"path": str(path), "sha256": sha256(path)}
    source_hashes = {
        "candidateMapSha256": sha256(map_path),
        "validatorExpansionSha256": sha256(expanded_path),
        "donorBatchPlanSha256": sha256(batch_path),
        "donorMotionProofSha256": sha256(proof_path),
        "nativeResourcesAssetsSha256": mapping["carrier"]["resourcesAssetsSha256"],
        "nativeDllSha256": mapping["carrier"]["nativeDllSha256"],
    }
    settings = batch["settings"]
    pivot = settings["groundPivotBottomOriginNormalized"]
    ground = settings["groundAnchorWorld"]
    directions = mapping["carrier"]["nativeFacingToDonorDirection"]
    records: list[dict] = []
    seen: set[str] = set()
    for row in expanded["frames"]:
        require(not (FORBIDDEN_SOURCE_FIELDS & set(row)),
                f"{row.get('sprite')} references semantic 16-fps frames")
        name = row["sprite"]
        require(name not in seen, f"Duplicate native target: {name}")
        seen.add(name)
        block = blocks[row["block"]]
        action = actions[row["donorClip"]]
        source = next(item["source"] for item in proof["actions"]
                      if item["riderClip"] == row["donorClip"])
        phase = int(row["phase"])
        count = int(block["phaseCount"])
        fraction = phase_fraction(phase, count, block["sampling"])
        require(abs(float(fraction) - float(row["donorFraction"])) <= 5e-9,
                f"Validator target phase mismatch: {name}")
        native_facing = int(row["nativeFacing"])
        direction = int(row["donorDirection"])
        require(direction == directions[native_facing], f"Direction map mismatch: {name}")
        require(row["donorClip"] == block["donorClip"], f"Clip map mismatch: {name}")
        require(row["renderMethod"] == "direct_donor_rig_evaluation",
                f"Semantic-PNG source forbidden: {name}")
        rider_fraction = (2 * fraction) % 1 if action["name"] == "lc_idle_1" else fraction
        horse_fraction = (Fraction(11, int(source["horse"]["range"][1] - 1))
                          if "freeze" in action["horseTiming"] else fraction)
        phase_by_kind = {"rider": rider_fraction, "horse": horse_fraction, "flag": fraction}
        source_frames = {kind: source_frame(source[kind]["range"], value)
                         for kind, value in phase_by_kind.items()}
        files = source_files[action["name"]]
        render_key = (f"{action['name']}_d{direction:02d}_"
                      f"q{fraction.numerator:03d}-{fraction.denominator:03d}")
        target_time = float(fraction) * float(action["durationSeconds"])
        rec = {
            "sprite": name, "nativeIndex": row["nativeIndex"], "suffix": row["suffix"],
            "nativeBlock": row["block"], "nativeParityFamily": row["nativeParityFamily"],
            "targetPhaseIndex": phase, "targetPhaseCount": count,
            "targetPhaseFraction": {"numerator": fraction.numerator,
                                    "denominator": fraction.denominator},
            "donorFraction": float(fraction),
            "targetDurationSeconds": float(action["durationSeconds"]),
            "targetPhaseTimeSeconds": target_time,
            "donorTimeSeconds": target_time,
            "nativeFacing": native_facing, "donorDirection": direction,
            "turntableDegrees": settings["turntableDegrees"][direction],
            "donorClip": action["name"], "horseClip": action["horseClip"],
            "flagClip": action["flagClip"],
            "sourceFrames": source_frames,
            "sourcePhaseFractions": {kind: {"numerator": value.numerator,
                                            "denominator": value.denominator}
                                     for kind, value in phase_by_kind.items()},
            "groundAnchorWorld": ground,
            "groundPivotBottomOriginNormalized": pivot,
            "renderMethod": "direct_donor_rig_evaluation",
            "renderKey": render_key,
            "sourceHashes": {
                "candidateMapSha256": source_hashes["candidateMapSha256"],
                "donorBatchPlanSha256": source_hashes["donorBatchPlanSha256"],
                "donorMotionProofSha256": source_hashes["donorMotionProofSha256"],
                "riderClipSha256": files["rider"]["sha256"],
                "horseClipSha256": files["horse"]["sha256"],
                "flagClipSha256": files["flag"]["sha256"],
            },
        }
        require(not (FORBIDDEN_SOURCE_FIELDS & set(rec)),
                f"Target plan acquired semantic sample fields: {name}")
        for kind, value in source_frames.items():
            low, high = source[kind]["range"]
            require(low <= value <= high, f"Donor {kind} frame outside range: {name}")
        records.append(rec)
    require(len(records) == len(seen) == EXPECTED_FRAMES, "Target record count changed")
    require(sum(row["suffix"] == "x" for row in records) == 512, "x-frame count changed")
    records.sort(key=lambda row: (row["nativeIndex"], row["suffix"]))
    unique_keys: dict[str, dict] = {}
    for row in records:
        key = row["renderKey"]
        if key in unique_keys:
            previous = unique_keys[key]
            for field in ("donorClip", "donorFraction", "donorDirection", "sourceFrames",
                          "sourceHashes", "groundPivotBottomOriginNormalized"):
                require(row[field] == previous[field],
                        f"Render alias has different {field}: {row['sprite']} and {previous['sprite']}")
        else:
            unique_keys[key] = row
    result = {
        "schema": "hobilar-knight-target-plan-v1",
        "status": "offline direct-evaluation candidate; no game atlas or install",
        "nativeSpritePrefix": mapping["carrier"]["spritePrefix"],
        "carrierChimpType": mapping["carrier"]["chimpType"],
        "carrierBodyFile": mapping["carrier"]["bodyFile"],
        "targetCount": len(records), "normalCount": 1568, "alternateCount": 512,
        "uniqueDirectRenderCount": len(unique_keys),
        "duplicateNativeSlots": len(records) - len(unique_keys),
        "samplingContract": "evaluate three donor rigs at every target rational phase; never select nearest 16-fps semantic PNG",
        "sourceHashes": source_hashes,
        "sourcePaths": {"candidateMap": str(map_path), "validatorExpansion": str(expanded_path),
                        "donorBatchPlan": str(batch_path), "donorMotionProof": str(proof_path)},
        "geometry": geometry, "donorFiles": source_files,
        "camera": {key: settings[key] for key in
                   ("cameraType", "cameraElevationDegrees", "canvasPixels", "orthoScale",
                    "candidatePixelsPerUnit", "groundAnchorWorld",
                    "groundPivotBottomOriginNormalized", "turntableDegrees")},
        "nativeBoundaryExceptions": mapping["nativeBoundaryExceptions"],
        "records": records,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "schema": result["schema"],
                      "targets": len(records), "normal": 1568, "x": 512,
                      "uniqueDirectRenders": len(unique_keys),
                      "sourceHashes": source_hashes}, indent=2))


if __name__ == "__main__":
    main()
