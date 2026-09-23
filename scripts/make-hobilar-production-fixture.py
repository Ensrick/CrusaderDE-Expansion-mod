"""Adapt three existing bounded proof frames into a SYNTHETIC schema fixture.

This exercises production checkpoint/finisher/validator interfaces without
rendering new sprites or granting production review gates. Its false gate and
synthetic status explicitly prevent render-hobilar-production.py from using it.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"
DEFAULT_PROOF = ROOT / "output/sh2-hobilar/color-mask-proof-20260922-225743"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--proof", type=Path, default=DEFAULT_PROOF)
    opt = parser.parse_args()
    out, plan_path, proof_path = opt.out.resolve(), opt.plan.resolve(), opt.proof.resolve()
    candidate_root = (ROOT / "output/sh2-hobilar/candidates").resolve()
    if not out.is_relative_to(candidate_root) or not out.name.startswith("synthetic-"):
        raise ValueError("Synthetic fixture must live in output/sh2-hobilar/candidates/synthetic-*")
    if out.exists():
        raise FileExistsError(out)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    proof = json.loads((proof_path / "proof-manifest.json").read_text(encoding="utf-8"))
    if len(proof["frames"]) != 3 or plan.get("plannedFrameCount") != 1960:
        raise ValueError("Expected the verified three-frame proof and 1,960-frame plan")
    by_key = {frame["key"]: frame for frame in plan["frames"]}
    out.mkdir(parents=True)
    gate_path = out / "fixture-gate-ALL-FALSE.json"
    save_json(gate_path, {"schema": "hobilar-production-gates-v1",
                          "planSha256": sha256(plan_path),
                          "status": "SYNTHETIC FIXTURE: NO USER OR NATIVE REVIEW APPROVAL",
                          "gates": {name: False for name in (
                              "spearAndPennantMountedEveryAction",
                              "frontOnlyCrossAndBannerMaskValidated",
                              "nativeKnightScaleAndPivotCompared",
                              "DEMountedCarrierActionMapVerified",
                              "twoFacingLightingApproved", "userArtQaApproved")}})
    job = {
        "schema": "hobilar-production-job-v1",
        "status": "SYNTHETIC THREE-FRAME FIXTURE; production renderer refuses this job",
        "candidate": str(out), "plan": str(plan_path), "plannedFrames": 1960,
        "settings": {"cyclesSamples": 16, "pennantScale": 1.0,
                     "pixelsPerUnit": 82.0, "shadowGroups": ["rider", "horse", "shield"]},
        "sourceHashes": {
            "plan": {"path": str(plan_path), "sha256": sha256(plan_path)},
            "proof": {"path": str(proof_path / "proof-manifest.json"),
                      "sha256": sha256(proof_path / "proof-manifest.json")},
        },
        "codeHashes": {name: sha256(ROOT / name) for name in (
            "scripts/render-hobilar-production.py", "scripts/finish-hobilar-production.py")},
        "reviewGateFile": str(gate_path), "reviewGateSha256": sha256(gate_path),
    }
    job_path = out / "job.json"
    save_json(job_path, job)
    job_sha = sha256(job_path)
    raw, finished = out / "raw", out / "finished"
    for base, children in ((raw, ("color", "mask", "shadow", "meta")),
                           (finished, ("color", "mask", "meta", "actions"))):
        for child in children:
            (base / child).mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("hobilar_fixture_finisher",
                                                  ROOT / "scripts/finish-hobilar-production.py")
    finisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(finisher)
    for source in proof["frames"]:
        key = source["key"]
        frame = by_key[key]
        color = raw / "color" / f"{key}.png"
        mask = raw / "mask" / f"{key}_m.png"
        shadow = raw / "shadow" / f"{key}.json"
        shutil.copy2(proof_path / source["color"], color)
        shutil.copy2(proof_path / source["mask"], mask)
        triangles = json.loads((proof_path / source["shadowGeometry"]).read_text(encoding="utf-8"))
        save_json(shadow, {"triangles": triangles, "groups": ["rider", "horse", "shield"],
                           "shadowSlopeWorld": [0.035, -0.09, 0]})
        raw_meta = {
            "schema": "hobilar-raw-frame-v1", "key": key, "jobSha256": job_sha,
            "action": frame["action"], "direction": frame["direction"],
            "sampleIndex": frame["sampleIndex"], "sourceFrames": frame["sourceFrames"],
            "pivotBottomOrigin": source["pivotBottomOrigin"],
            "pennant": source["pennant"], "pennantScale": 1.0,
            "shadowGroups": ["rider", "horse", "shield"],
            "shadowTriangleCount": len(triangles),
            "outputs": {
                "color": {"file": str(color.relative_to(raw)), "sha256": sha256(color)},
                "mask": {"file": str(mask.relative_to(raw)), "sha256": sha256(mask)},
                "shadow": {"file": str(shadow.relative_to(raw)), "sha256": sha256(shadow)},
            },
        }
        raw_meta_path = raw / "meta" / f"{key}.json"
        save_json(raw_meta_path, raw_meta)
        record = finisher.finish_frame(frame, raw_meta, raw, finished, 82.0,
                                       job_sha, sha256(raw_meta_path))
        save_json(finished / "meta" / f"{key}.json", record)
    save_json(out / "SYNTHETIC-FIXTURE.json", {
        "status": "Three reused proof frames; not a production render or approval",
        "sourceProof": str(proof_path), "frameKeys": [source["key"] for source in proof["frames"]],
        "gateValues": "ALL FALSE", "nativeAtlasPacked": False, "gameInstalled": False,
    })
    print(json.dumps({"syntheticFixture": str(out), "frames": 3,
                      "productionRendererEnabled": False}, indent=2))


if __name__ == "__main__":
    main()
