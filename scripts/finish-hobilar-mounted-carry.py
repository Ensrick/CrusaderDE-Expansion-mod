"""UNIT-05l: finish mounted-carry raw renders with the unchanged v2 recipe.

Runs finish-hobilar-production.finish_frame (compact shadow, crop, team R,
native cutaway G) on every raw key in a mounted-carry-* directory and writes
finished/ plus carry-overlay.json. Proof directories finish their subset; the
packer later requires the full 96 idle + 256 walk + 256 canter set.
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
CLIPS = {"lc_idle_1": 96, "lc_walk": 256, "lc_canter": 256}
CONTACT_TOLERANCE = 0.05

spec = importlib.util.spec_from_file_location(
    "hobilar_carry_finish_helpers", ROOT / "scripts/finish-hobilar-production.py")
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


def small(value: object, limit: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and \
        math.isfinite(value) and 0 <= value <= limit


def check_raw(meta: dict, record: dict, aliases: list[str], key: str) -> None:
    spear, contact, drape, rear = (meta.get(name) for name in
                                   ("spear", "flagEdgeContact", "freeClothDrape", "rearward"))
    require(meta.get("schema") == "hobilar-mounted-carry-raw-v1" and meta.get("key") == key and
            meta.get("baseJobSha256") == FROZEN_JOB_SHA256 and
            sorted(meta.get("nativeAliases", [])) == sorted(aliases) and
            meta.get("sourceFrames") == record["sourceFrames"] and
            meta.get("targetPhaseFraction") == record["targetPhaseFraction"] and
            meta.get("pixelsPerUnit") == 82.0 and meta.get("shadowTriangleCount") == 1807,
            f"Raw carry source differs from frozen mapping: {key}")
    require(abs(spear["angleAfterDegrees"] - 62.0) <= 0.05 and small(spear["handError"], 0.05) and
            spear["tipAfter"][2] >= 45,
            f"Spear not at 62 degree carry in hand: {key}")
    require(all(small(e, CONTACT_TOLERANCE) for e in contact["endpointErrors"]) and
            small(meta["pennantRootError"], CONTACT_TOLERANCE) and
            drape.get("rootEdgePinnedVertexIds") == [0, 4, 19, 20] and
            drape.get("vertices") == 22 and drape.get("faces") == 18 and
            small(drape.get("maxPinnedVertexDisplacement"), 0.0001) and
            small(drape.get("maxFrontBackRootDuplicateError"), 0.0001) and
            small(drape.get("maxActualShaftContactError"), CONTACT_TOLERANCE) and
            drape["triangleAreaRatioRange"][0] > 0.5 and drape["faceNormalDotRange"][0] > 0.5,
            f"Pennant root contact or cloth integrity failed: {key}")
    require(rear["rearProjection"] >= 10 and rear["freeEdgeMinRearProjection"] > 0,
            f"Pennant does not trail to horse rear: {key}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carry", type=Path, required=True)
    opt = parser.parse_args()
    carry = opt.carry.resolve()
    require(carry.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) and
            carry.name.startswith("mounted-carry-") and carry.is_dir(),
            "Expected an existing output/sh2-hobilar/mounted-carry-* directory")
    top = carry / "carry-overlay.json"
    require(not top.exists(), "Refusing to overwrite a finished carry overlay")
    require(sha256(TARGET / "job.json") == FROZEN_JOB_SHA256, "Frozen v2 job changed")
    for filename, digest in BASE_SHAS.items():
        require(sha256(BASE / filename) == digest, f"Frozen atlas changed: {filename}")
    by_key: dict[str, list[str]] = defaultdict(list)
    for frame in read_json(BASE / "atlas.json")["frames"]:
        by_key[frame["sourceKey"]].append(frame["name"])
    plan = read_json(Path(read_json(TARGET / "job.json")["plan"]))
    records = {r["renderKey"]: r for r in plan["records"] if r["donorClip"] in CLIPS}
    manifests = {}
    for clip in CLIPS:
        path = carry / f"manifest-{clip}.json"
        if path.is_file():
            manifests[clip] = read_json(path)
    require(bool(manifests), "No completed carry action manifests")
    samples = {m["samples"] for m in manifests.values()}
    modes = {m["mode"] for m in manifests.values()}
    require(len(samples) == 1 and len(modes) == 1, "Mixed sample counts or modes in one carry candidate")
    raw, finished = carry / "raw", carry / "finished"
    for child in ("color", "mask", "meta"):
        (finished / child).mkdir(parents=True, exist_ok=True)
    entries = []
    for clip, manifest in manifests.items():
        keys = manifest["keys"]
        if manifest["mode"] == "full":
            require(len(set(keys)) == CLIPS[clip] and
                    set(keys) == {k for k, r in records.items() if r["donorClip"] == clip},
                    f"{clip}: full manifest does not cover every exact source")
        for key in sorted(keys):
            record = records[key]
            raw_meta_path = raw / "meta" / f"{key}.json"
            raw_meta = read_json(raw_meta_path)
            check_raw(raw_meta, record, by_key[key], key)
            frozen_meta = read_json(TARGET / "finished/meta" / f"{key}.json")
            require(all(abs(raw_meta["pivotBottomOrigin"][i] -
                            frozen_meta["originalPivotBottomOrigin"][i]) < 1e-7 for i in (0, 1)),
                    f"Original ground pivot differs: {key}")
            virtual = {"key": key, "action": clip, "direction": record["donorDirection"],
                       "sampleIndex": record["targetPhaseIndex"],
                       "timeSeconds": record["donorTimeSeconds"],
                       "sourceFrames": record["sourceFrames"],
                       "groundPivotBottomOriginNormalized": record["groundPivotBottomOriginNormalized"]}
            finished_meta = semantic.finish_frame(virtual, raw_meta, raw, finished, 82.0,
                                                  FROZEN_JOB_SHA256, sha256(raw_meta_path))
            finished_meta.update({"schema": "hobilar-knight-carry-overlay-source-v1",
                                  "sourceKey": key, "baseJobSha256": FROZEN_JOB_SHA256,
                                  "pixelsPerUnit": 82.0, "nativeAliases": by_key[key],
                                  "donorClip": clip,
                                  "sourceRawMetaSha256": sha256(raw_meta_path),
                                  "lanceAngleDegrees": raw_meta["spear"]["angleAfterDegrees"],
                                  "rearProjection": raw_meta["rearward"]["rearProjection"]})
            meta_path = finished / "meta" / f"{key}.json"
            meta_path.write_text(json.dumps(finished_meta, indent=2) + "\n", encoding="utf-8")
            entries.append({"sourceKey": key, "donorClip": clip,
                            "color": {"file": str((finished / finished_meta["outputs"]["color"]["file"]).relative_to(carry)),
                                      "sha256": finished_meta["outputs"]["color"]["sha256"]},
                            "mask": {"file": str((finished / finished_meta["outputs"]["mask"]["file"]).relative_to(carry)),
                                     "sha256": finished_meta["outputs"]["mask"]["sha256"]},
                            "meta": {"file": str(meta_path.relative_to(carry)), "sha256": sha256(meta_path)}})
    manifest = {"schema": "hobilar-knight-carry-overlay-v1",
                "status": "finished offline carry source art; no atlas or game install",
                "mode": modes.pop(), "samples": samples.pop(),
                "baseJobSha256": FROZEN_JOB_SHA256, "pixelsPerUnit": 82.0,
                "baseAtlasSha256": BASE_SHAS["atlas.png"], "baseMaskSha256": BASE_SHAS["atlas_m.png"],
                "baseJsonSha256": BASE_SHAS["atlas.json"],
                "actionManifests": {clip: sha256(carry / f"manifest-{clip}.json") for clip in manifests},
                "sources": entries}
    top.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"HOBILAR_CARRY_OVERLAY={top} sources={len(entries)}", flush=True)


if __name__ == "__main__":
    main()
