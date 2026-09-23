"""Finish exact-rational Knight target renders with the validated DE sprite recipe.

One finished color/mask pair is written per unique renderKey, never per native
slot. A later alias manifest points each of the 2,080 native names at that pair.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hobilar_semantic_finish_helpers",
                                              ROOT / "scripts/finish-hobilar-production.py")
semantic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(semantic)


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


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--keys", default="", help="Smoke renderKey list; full jobs omit it")
    return parser.parse_args()


def complete_finished(path: Path, finished: Path, raw_meta_sha: str, job_sha: str) -> bool:
    if not path.is_file():
        return False
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
        return (meta.get("schema") == "hobilar-knight-target-finished-v1" and
                meta.get("rawMetaSha256") == raw_meta_sha and
                meta.get("jobSha256") == job_sha and
                all((finished / value["file"]).is_file() and
                    sha256(finished / value["file"]) == value["sha256"]
                    for value in meta["outputs"].values()))
    except (ValueError, KeyError, OSError):
        return False


def main() -> None:
    opt = args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job.get("mode") not in ("smoke", "full"):
        raise ValueError("Missing target-slot job")
    if sha256(Path(job["plan"])) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Target plan changed after job creation")
    for name in ("scripts/finish-hobilar-knight-target.py", "scripts/finish-hobilar-production.py"):
        if sha256(ROOT / name) != job["codeHashes"][name]:
            raise ValueError(f"Finisher code changed after job creation: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Wrong native Knight target plan")
    aliases: dict[str, list[dict]] = {}
    for record in plan["records"]:
        aliases.setdefault(record["renderKey"], []).append(record)
    requested = {key.strip() for key in opt.keys.split(",") if key.strip()}
    if job["mode"] == "smoke":
        if requested != set(job["smokeRenderKeys"]) or opt.action != "lc_walk":
            raise ValueError("Smoke job may finish only the two selected walk phases")
    elif requested or not job.get("fullArtQaSha256"):
        raise ValueError("Full target finishing requires audited art/direction QA")
    selected = [group[0] for key, group in aliases.items()
                if group[0]["donorClip"] == opt.action and
                (job["mode"] == "full" or key in requested)]
    if not selected:
        raise ValueError("No selected render keys")
    raw, finished = candidate / "raw", candidate / "finished"
    for child in ("color", "mask", "meta", "actions"):
        (finished / child).mkdir(parents=True, exist_ok=True)
    job_sha = sha256(job_path)
    completed = skipped = 0
    for record in selected:
        key = record["renderKey"]
        raw_meta_path = raw / "meta" / f"{key}.json"
        if not raw_meta_path.is_file():
            raise FileNotFoundError(f"Missing raw target render: {key}")
        raw_meta_sha = sha256(raw_meta_path)
        target_meta = finished / "meta" / f"{key}.json"
        if complete_finished(target_meta, finished, raw_meta_sha, job_sha):
            skipped += 1
            continue
        raw_meta = json.loads(raw_meta_path.read_text(encoding="utf-8"))
        if raw_meta.get("jobSha256") != job_sha or raw_meta.get("renderKey") != key or \
           raw_meta.get("targetPhaseFraction") != record["targetPhaseFraction"] or \
           raw_meta.get("sourceFrames") != record["sourceFrames"]:
            raise ValueError(f"Raw target checkpoint differs from exact plan: {key}")
        virtual_frame = {
            "key": key, "action": record["donorClip"],
            "direction": record["donorDirection"],
            "sampleIndex": record["targetPhaseIndex"],
            "timeSeconds": record["donorTimeSeconds"],
            "sourceFrames": record["sourceFrames"],
            "groundPivotBottomOriginNormalized": record["groundPivotBottomOriginNormalized"],
        }
        adapter = dict(raw_meta)
        adapter["key"] = key
        result = semantic.finish_frame(virtual_frame, adapter, raw, finished,
                                       job["settings"]["pixelsPerUnit"], job_sha, raw_meta_sha)
        result.update({
            "schema": "hobilar-knight-target-finished-v1", "renderKey": key,
            "representativeSprite": record["sprite"],
            "nativeAliases": [item["sprite"] for item in aliases[key]],
            "targetPhaseFraction": record["targetPhaseFraction"],
            "targetPhaseCount": record["targetPhaseCount"],
            "renderMethod": "direct_donor_rig_evaluation",
            "shieldMaterialPolicy": job["settings"]["shieldMaterialPolicy"],
        })
        write_json_atomic(target_meta, result)
        completed += 1
    if job["mode"] == "full":
        keys = [record["renderKey"] for record in selected]
        write_json_atomic(finished / "actions" / f"{opt.action}.json",
                          {"schema": "hobilar-knight-target-action-v1", "action": opt.action,
                           "jobSha256": job_sha, "renderKeys": keys, "count": len(keys)})
    print(json.dumps({"action": opt.action, "finished": completed, "skipped": skipped,
                      "selectedUniqueKeys": len(selected), "mode": job["mode"]}, indent=2))


if __name__ == "__main__":
    main()
