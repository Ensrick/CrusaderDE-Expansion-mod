"""Finish a 96-key upright-idle raw render for the idle-only atlas packer.

This runs the unchanged DE shadow, crop, team, and cutaway recipe from
finish-hobilar-production.py. Its input and output stay in a fresh offline
idle-spear-overlay directory; the frozen atlas and game are read-only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FROZEN_JOB_SHA256 = "59b3065b72016ef3e30cca91484535c5575577bf7598ae4f22e657f9ba8de8f8"
BASE_SHAS = {
    "atlas.png": "e057a1b8ebc7622bbec96c07202dbc8c821c89d7e728ffa7221d08296606279d",
    "atlas_m.png": "0d42e2f2ff01abc01cf4b7e5208e0a430309c062fea9bda44e47a5309354defd",
    "atlas.json": "afecb6241c0483de67eb63dfc63e0ef8d864887880ababb9054f939a7e67cb41",
}
TARGET = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923"
BASE = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923"

spec = importlib.util.spec_from_file_location(
    "hobilar_idle_finish_helpers", ROOT / "scripts/finish-hobilar-production.py")
semantic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(semantic)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def small_error(value: object, limit: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and \
        math.isfinite(value) and 0 <= value <= limit


def require_edge_attached(row: dict, raw_meta: dict, key: str) -> None:
    """Bind the finished source to measured, two-ended pennant shaft contact."""
    contact = raw_meta.get("flagEdgeContact")
    drape = raw_meta.get("freeClothDrape")
    alignment = row.get("flagEdgeAlignment")
    require(isinstance(contact, dict) and row.get("flagEdgeContact") == contact and
            isinstance(alignment, dict) and
            isinstance(alignment.get("clothEndpointErrorsBeforeScale"), list) and
            len(alignment["clothEndpointErrorsBeforeScale"]) == 2 and
            all(small_error(error, 0.05)
                for error in alignment["clothEndpointErrorsBeforeScale"]) and
            isinstance(contact.get("endpointErrors"), list) and
            len(contact["endpointErrors"]) == 2 and
            all(small_error(error, 0.05) for error in contact["endpointErrors"]),
            f"Pennant edge is not attached at both ends: {key}")
    require(isinstance(drape, dict) and row.get("freeClothDrape") == drape and
            isinstance(drape.get("amount"), (int, float)) and
            not isinstance(drape["amount"], bool) and
            math.isfinite(drape["amount"]) and 0 < drape["amount"] <= 1 and
            drape.get("rootEdgePinnedVertexIds") == [0, 4, 19, 20] and
            drape.get("vertices") == 22 and drape.get("faces") == 18 and
            small_error(drape.get("maxPinnedVertexDisplacement"), 0.0001) and
            small_error(drape.get("maxFrontBackRootDuplicateError"), 0.0001) and
            small_error(drape.get("maxActualShaftContactError"), 0.05),
            f"Draped pennant did not retain its four shaft pins: {key}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", type=Path, required=True)
    opt = parser.parse_args()
    overlay = opt.overlay.resolve()
    root = (ROOT / "output/sh2-hobilar").resolve()
    require(overlay.is_relative_to(root) and overlay.name.startswith("idle-spear-overlay-") and
            overlay.is_dir(), "Overlay must be an existing offline idle-spear-overlay-* directory")
    top = overlay / "idle-overlay.json"
    require(not top.exists(), "Refusing to overwrite a completed idle overlay")
    job = TARGET / "job.json"
    require(sha256(job) == FROZEN_JOB_SHA256, "Frozen v2 job changed")
    for filename, digest in BASE_SHAS.items():
        require(sha256(BASE / filename) == digest, f"Frozen atlas changed: {filename}")
    base_atlas = read_json(BASE / "atlas.json")
    by_key: dict[str, list[str]] = defaultdict(list)
    for frame in base_atlas["frames"]:
        by_key[frame["sourceKey"]].append(frame["name"])
    idle = {key for key in by_key if key.startswith("lc_idle_1_d")}
    require(len(idle) == 96 and all(len(by_key[key]) == 4 for key in idle),
            "Frozen native idle aliases changed")
    plan = read_json(Path(read_json(job)["plan"]))
    exact = {record["renderKey"]: record for record in plan["records"]
             if record["donorClip"] == "lc_idle_1"}
    require(set(exact) == idle, "Target plan idle source set differs from frozen atlas")
    raw_manifest = read_json(overlay / "manifest.json")
    require(raw_manifest.get("schema") == "hobilar-idle-spear-proof-v1" and
            raw_manifest.get("allIdle") is True and
            raw_manifest.get("edgeAttached") is True and
            raw_manifest.get("frozenJobSha256", "").lower() == FROZEN_JOB_SHA256 and
            raw_manifest.get("pixelsPerUnit") == 82.0 and
            raw_manifest.get("samples") == 64 and
            raw_manifest.get("angleDegrees") == 62.0 and
            len(raw_manifest.get("rows", [])) == 96 and
            {row["renderKey"] for row in raw_manifest["rows"]} == idle,
            "Raw overlay is not a complete approved 96-key/64-sample/PPU82 render")
    rows = {row["renderKey"]: row for row in raw_manifest["rows"]}
    raw, finished = overlay / "raw", overlay / "finished"
    for child in ("color", "mask", "meta"):
        (finished / child).mkdir(parents=True, exist_ok=True)
    entries = []
    for key in sorted(idle):
        record = exact[key]
        raw_meta_path = raw / "meta" / f"{key}.json"
        require(raw_meta_path.is_file(), f"Missing raw idle metadata: {key}")
        raw_meta = read_json(raw_meta_path)
        require(raw_meta.get("schema") == "hobilar-idle-spear-raw-v1" and
                raw_meta.get("sourceKey") == key and
                raw_meta.get("baseJobSha256") == FROZEN_JOB_SHA256 and
                raw_meta.get("nativeAliases") == by_key[key] and
                raw_meta.get("sourceFrames") == record["sourceFrames"] and
                raw_meta.get("targetPhaseFraction") == record["targetPhaseFraction"] and
                raw_meta.get("pixelsPerUnit") == 82.0 and
                raw_meta.get("shadowTriangleCount") == 1807,
                f"Raw idle source differs from frozen mapping: {key}")
        row = rows[key]
        require_edge_attached(row, raw_meta, key)
        require(row.get("candidateColorSha256") == raw_meta.get("outputs", {}).get("color", {}).get("sha256") and
                row.get("candidateMaskSha256") == raw_meta.get("outputs", {}).get("mask", {}).get("sha256") and
                row.get("shadowTrianglesUnchanged") == 1807 and
                row.get("pivot") == raw_meta.get("pivotBottomOrigin"),
                f"Raw render rows and checkpoints disagree: {key}")
        frozen_raw_meta_path = TARGET / "raw/meta" / f"{key}.json"
        frozen_raw_meta = read_json(frozen_raw_meta_path)
        require(raw_meta.get("frozenRawMetaSha256") == sha256(frozen_raw_meta_path) and
                frozen_raw_meta.get("jobSha256") == FROZEN_JOB_SHA256 and
                raw_meta.get("outputs", {}).get("shadow", {}).get("sha256") ==
                frozen_raw_meta.get("outputs", {}).get("shadow", {}).get("sha256"),
                f"Compact shadow differs from frozen v2 source: {key}")
        for kind, entry in raw_meta["outputs"].items():
            file = (raw / entry["file"]).resolve()
            require(file.is_relative_to(raw) and file.is_file() and sha256(file) == entry["sha256"],
                    f"Raw {kind} SHA mismatch: {key}")
        frozen_meta = read_json(TARGET / "finished/meta" / f"{key}.json")
        require(frozen_meta["jobSha256"] == FROZEN_JOB_SHA256 and
                all(abs(raw_meta["pivotBottomOrigin"][i] -
                        frozen_meta["originalPivotBottomOrigin"][i]) < 1e-7 for i in (0, 1)),
                f"Original ground pivot differs: {key}")
        virtual = {"key": key, "action": "lc_idle_1",
                   "direction": record["donorDirection"],
                   "sampleIndex": record["targetPhaseIndex"],
                   "timeSeconds": record["donorTimeSeconds"],
                   "sourceFrames": record["sourceFrames"],
                   "groundPivotBottomOriginNormalized": record["groundPivotBottomOriginNormalized"]}
        finished_meta = semantic.finish_frame(
            virtual, raw_meta, raw, finished, 82.0, FROZEN_JOB_SHA256, sha256(raw_meta_path))
        finished_meta.update({"schema": "hobilar-knight-idle-overlay-source-v1",
                              "sourceKey": key, "baseJobSha256": FROZEN_JOB_SHA256,
                              "pixelsPerUnit": 82.0, "nativeAliases": by_key[key],
                              "sourceRawMetaSha256": sha256(raw_meta_path),
                              "frozenFinishedMetaSha256": sha256(TARGET / "finished/meta" / f"{key}.json"),
                              "lanceAngleDegrees": raw_meta["spear"]["angleAfterDegrees"],
                              "pennantRootError": raw_meta["pennantRootError"]})
        meta_path = finished / "meta" / f"{key}.json"
        meta_path.write_text(json.dumps(finished_meta, indent=2) + "\n", encoding="utf-8")
        entries.append({"sourceKey": key,
                        "color": {"file": str((finished / finished_meta["outputs"]["color"]["file"]).relative_to(overlay)),
                                  "sha256": finished_meta["outputs"]["color"]["sha256"]},
                        "mask": {"file": str((finished / finished_meta["outputs"]["mask"]["file"]).relative_to(overlay)),
                                 "sha256": finished_meta["outputs"]["mask"]["sha256"]},
                        "meta": {"file": str(meta_path.relative_to(overlay)), "sha256": sha256(meta_path)}})
        print(f"HOBILAR_IDLE_FINISHED={key}", flush=True)
    manifest = {"schema": "hobilar-knight-idle-overlay-v1",
                "status": "finished offline idle-only source art; no atlas or game install",
                "baseJobSha256": FROZEN_JOB_SHA256,
                "pixelsPerUnit": 82.0,
                "baseAtlasSha256": BASE_SHAS["atlas.png"],
                "baseMaskSha256": BASE_SHAS["atlas_m.png"],
                "baseJsonSha256": BASE_SHAS["atlas.json"],
                "rawManifestSha256": sha256(overlay / "manifest.json"),
                "sources": entries}
    top.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_IDLE_OVERLAY=" + str(top), flush=True)


if __name__ == "__main__":
    main()
