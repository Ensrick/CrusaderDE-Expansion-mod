"""Map every native Knight sprite name to a hashed exact-pose Hobilar render.

Partial smoke output still lists all 2,080 slots, with absent renders marked
planned. Only a complete 944-render audit writes native-aliases.json for packing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_atomic(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def verified_finished(candidate: Path, key: str, job_sha: str) -> dict | None:
    meta_path = candidate / "finished/meta" / f"{key}.json"
    if not meta_path.is_file():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("schema") != "hobilar-knight-target-finished-v1" or \
       meta.get("renderKey") != key or meta.get("jobSha256") != job_sha or \
       meta.get("renderMethod") != "direct_donor_rig_evaluation":
        raise ValueError(f"Invalid finished target checkpoint: {key}")
    raw_meta = candidate / "raw/meta" / f"{key}.json"
    if not raw_meta.is_file() or sha256(raw_meta) != meta["rawMetaSha256"]:
        raise ValueError(f"Raw and finished target checkpoints differ: {key}")
    for item in meta["outputs"].values():
        path = (candidate / "finished" / item["file"]).resolve()
        if not path.is_relative_to(candidate / "finished") or not path.is_file() or \
           sha256(path) != item["sha256"]:
            raise ValueError(f"Finished target PNG changed: {key}")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1":
        raise ValueError("Wrong target render job")
    plan_path = Path(job["plan"])
    if sha256(plan_path) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Target plan changed")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Wrong 2,080-slot target plan")
    job_sha = sha256(job_path)
    unique_keys = {record["renderKey"] for record in plan["records"]}
    if len(unique_keys) != plan["uniqueDirectRenderCount"] or len(unique_keys) != 944:
        raise ValueError("Target plan unique-render count differs")
    finished_by_key = {key: verified_finished(candidate, key, job_sha) for key in unique_keys}
    aliases = []
    for record in plan["records"]:
        key = record["renderKey"]
        meta = finished_by_key[key]
        entry = {
            "sprite": record["sprite"], "nativeIndex": record["nativeIndex"],
            "suffix": record["suffix"], "nativeBlock": record["nativeBlock"],
            "nativeFacing": record["nativeFacing"],
            "donorDirection": record["donorDirection"],
            "donorClip": record["donorClip"], "renderKey": key,
            "targetPhaseFraction": record["targetPhaseFraction"],
            "sourceFrames": record["sourceFrames"],
            "status": "rendered" if meta else "planned",
        }
        if meta:
            if record["sprite"] not in meta["nativeAliases"] or \
               meta["targetPhaseFraction"] != record["targetPhaseFraction"] or \
               meta["sourceFrames"] != record["sourceFrames"]:
                raise ValueError(f"Alias differs from shared direct render: {record['sprite']}")
            for kind in ("color", "mask"):
                output = meta["outputs"][kind]
                entry[kind] = {"file": str(Path("finished") / output["file"]),
                               "sha256": output["sha256"]}
            meta_path = candidate / "finished/meta" / f"{key}.json"
            entry["finishedMeta"] = {"file": str(meta_path.relative_to(candidate)),
                                     "sha256": sha256(meta_path)}
            entry["croppedPivotBottomOrigin"] = meta["croppedPivotBottomOrigin"]
        aliases.append(entry)
    present = sum(meta is not None for meta in finished_by_key.values())
    if present != 944 and not opt.allow_partial:
        raise ValueError(f"Native alias manifest requires all 944 unique renders; present {present}")
    report = {
        "schema": "hobilar-knight-native-aliases-v1",
        "status": "complete" if present == 944 else "partial-smoke",
        "jobSha256": job_sha, "targetPlanSha256": sha256(plan_path),
        "nativeSlotCount": 2080, "uniqueRenderCount": 944,
        "uniqueRendersPresent": present,
        "renderedNativeSlots": sum(entry["status"] == "rendered" for entry in aliases),
        "aliases": aliases,
        "packable": present == 944 and job["mode"] == "full",
    }
    target = candidate / ("native-aliases.json" if report["packable"] else "aliases.partial.json")
    write_json_atomic(target, report)
    print(json.dumps({"manifest": str(target), "status": report["status"],
                      "nativeSlots": 2080, "uniqueRendersPresent": present,
                      "renderedNativeSlots": report["renderedNativeSlots"],
                      "packable": report["packable"]}, indent=2))


if __name__ == "__main__":
    main()
