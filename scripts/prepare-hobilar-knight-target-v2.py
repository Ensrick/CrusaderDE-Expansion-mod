"""Freeze the v2 white-cross Hobilar into 2,080 Knight slots/944 renders.

Smoke mode is limited to two explicit native slots, defaulting to 0x and 1x
at the exact 1/32 movement midpoint in two facings.
Full mode requires a later shield/direction/motion art QA record; it is not
authorized by the earlier semantic donor proof or this smoke candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = ROOT / "output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json"
DEFAULT_EVIDENCE = ROOT / "runtime-research/hobilar-semantic-first-pass-evidence.json"
DEFAULT_TEXTURE = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png"
DEFAULT_MASK = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png"
DEFAULT_SHIELD = ROOT / "output/sh2-hobilar/shield-team-candidate-20260922/manifest.json"
DEFAULT_FLAG = ROOT / "output/sh2-hobilar/v2-pennant-cross-uvmask-20260923-v3/manifest.json"
CODE_FILES = (
    "scripts/prepare-hobilar-knight-target-v2.py",
    "scripts/render-hobilar-knight-target-v2.py",
    "scripts/render-hobilar-v2-art-proof.py",
    "scripts/validate-hobilar-knight-target-v2.py",
    "scripts/render-hobilar-knight-target.py",
    "scripts/finish-hobilar-knight-target.py",
    "scripts/build-hobilar-knight-aliases.py",
    "scripts/validate-hobilar-knight-target.py",
    "scripts/render-hobilar-production.py",
    "scripts/finish-hobilar-production.py",
    "scripts/render-hobilar-color-mask-proof.py",
    "scripts/render-hobilar-batch-sample.py",
    "scripts/preview-hobilar.py",
    "hobilar_flag_mount.py",
    "hobilar_mount.py",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_atomic(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def source_entry(path: Path) -> dict:
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return {"path": str(path), "sha256": sha256(path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--texture", type=Path, default=DEFAULT_TEXTURE)
    parser.add_argument("--uv-mask", type=Path, default=DEFAULT_MASK)
    parser.add_argument("--shield-manifest", type=Path, default=DEFAULT_SHIELD)
    parser.add_argument("--flag-manifest", type=Path, default=DEFAULT_FLAG)
    parser.add_argument("--smoke-slots", default="body_knight-0x,body_knight-1x")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--art-qa", type=Path)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--resume", action="store_true")
    opt = parser.parse_args()
    if not 8 <= opt.samples <= 256:
        raise ValueError("Samples must be 8..256")
    plan_path, candidate = opt.plan.resolve(), opt.candidate.resolve()
    candidate_root = (ROOT / "output/sh2-hobilar/candidates").resolve()
    if not candidate.is_relative_to(candidate_root) or candidate == candidate_root or \
       not re.fullmatch(r"[A-Za-z0-9_-]+", candidate.name):
        raise ValueError(f"Candidate must be a named directory under {candidate_root}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or \
       (plan.get("targetCount"), plan.get("uniqueDirectRenderCount")) != (2080, 944):
        raise ValueError("Expected exact Knight target plan with 2,080 slots and 944 unique poses")
    records = plan["records"]
    if len(records) != 2080 or len({item["sprite"] for item in records}) != 2080 or \
       len({item["renderKey"] for item in records}) != 944:
        raise ValueError("Target plan slot/render coverage changed")
    by_sprite = {item["sprite"]: item for item in records}
    smoke_slots = [name.strip() for name in opt.smoke_slots.split(",") if name.strip()]
    if len(smoke_slots) != 2 or len(set(smoke_slots)) != 2 or any(name not in by_sprite for name in smoke_slots):
        raise ValueError("Exactly two distinct native target smoke slots are required")
    smoke_keys = [by_sprite[name]["renderKey"] for name in smoke_slots]
    if len(set(smoke_keys)) != 2 or any(by_sprite[name]["donorClip"] != "lc_walk" for name in smoke_slots):
        raise ValueError("Two smoke slots must resolve to distinct exact walk poses")
    evidence_path = opt.evidence.resolve()
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    if evidence.get("schema") != "hobilar-semantic-bake-evidence-v1" or \
       evidence.get("sourceActionCount") != 13 or \
       evidence.get("artSettings", {}).get("pixelsPerUnit") != 82 or \
       evidence.get("artSettings", {}).get("look") != "Medium High Contrast":
        raise ValueError("First-pass Hobilar art/source evidence changed")
    shield_manifest_path = opt.shield_manifest.resolve()
    shield_manifest = json.loads(shield_manifest_path.read_text(encoding="utf-8"))
    if shield_manifest.get("schema") != "hobilar-shield-team-candidate-v1" or \
       shield_manifest.get("meshFaces") != 62 or \
       shield_manifest.get("nonpaintRgbaBitwisePreserved") is not True or \
       shield_manifest.get("packedSpecularAlphaBitwisePreserved") is not True:
        raise ValueError("Shield face-only art candidate is not the audited version")
    shield_neutral = shield_manifest["files"]["neutralDiffuse"]
    shield_mask = shield_manifest["files"]["faceUvMask"]
    for item in (shield_neutral, shield_mask):
        if source_entry(Path(item["path"]))["sha256"].upper() != item["sha256"]:
            raise ValueError("Shield neutral diffuse or UV mask differs from art manifest")
    flag_manifest_path = opt.flag_manifest.resolve()
    flag_manifest = json.loads(flag_manifest_path.read_text(encoding="utf-8"))
    if flag_manifest.get("schema") != "hobilar-v2-pennant-cross-uvmask-v1" or \
       flag_manifest.get("flagFaces") != 18 or flag_manifest.get("frontAndBackShareUv") is not True:
        raise ValueError("Expected audited two-sided, cross-only v2 pennant UV mask")
    flag_mask = flag_manifest["mask"]
    if source_entry(Path(flag_mask["path"]))["sha256"] != flag_mask["sha256"]:
        raise ValueError("V2 pennant mask differs from its frozen art manifest")
    sources = {
        "plan": source_entry(plan_path),
        "firstPassEvidence": source_entry(evidence_path),
        "neutralDiffuse": source_entry(opt.texture),
        "frontCrossUvMask": source_entry(opt.uv_mask),
        "nativeHorseDiffuse": source_entry(Path(plan["geometry"]["horse"]["path"]).parent / "horse_light_cavalry.dds"),
        "nativeEquipmentDiffuse": source_entry(Path(plan["geometry"]["rider"]["path"]).parent / "light_cavalry.dds"),
        "shieldArtManifest": source_entry(shield_manifest_path),
        "shieldNeutralDiffuse": source_entry(Path(shield_neutral["path"])),
        "shieldFaceUvMask": source_entry(Path(shield_mask["path"])),
        "flagArtManifest": source_entry(flag_manifest_path),
        "flagCrossUvMask": source_entry(Path(flag_mask["path"])),
    }
    for name, item in plan["geometry"].items():
        entry = source_entry(Path(item["path"]))
        if entry["sha256"].upper() != item["sha256"]:
            raise ValueError(f"Target-plan donor geometry hash changed: {name}")
        sources[f"geometry:{name}"] = entry
    for action, files in plan["donorFiles"].items():
        for kind, item in files.items():
            entry = source_entry(Path(item["path"]))
            if entry["sha256"].upper() != item["sha256"]:
                raise ValueError(f"Target-plan {action} {kind} hash changed")
            sources[f"clip:{action}:{kind}"] = entry
    for name, path_str in plan["sourcePaths"].items():
        path = Path(path_str)
        entry = source_entry(path)
        field = {"candidateMap": "candidateMapSha256",
                 "validatorExpansion": "validatorExpansionSha256",
                 "donorBatchPlan": "donorBatchPlanSha256",
                 "donorMotionProof": "donorMotionProofSha256"}[name]
        if entry["sha256"].upper() != plan["sourceHashes"][field]:
            raise ValueError(f"Target-plan provenance changed: {name}")
        sources[f"planSource:{name}"] = entry
    code_hashes = {}
    for name in CODE_FILES:
        path = ROOT / name
        if not path.is_file():
            raise FileNotFoundError(path)
        code_hashes[name] = sha256(path)
    job = {
        "schema": "hobilar-knight-target-job-v1",
        "artVariant": "hobilar-v2-white-cross-tip-banner",
        "status": "v2 exact-rational native target candidate; no atlas or game install",
        "mode": opt.mode,
        "candidate": str(candidate), "plan": str(plan_path),
        "targetSlots": 2080, "uniqueDirectRenders": 944,
        "smokeSlots": smoke_slots, "smokeRenderKeys": smoke_keys,
        "settings": {"cyclesSamples": opt.samples, "pennantScale": 0.65,
                     "pixelsPerUnit": 82.0, "look": "Medium High Contrast",
                     "cameraElevationDegrees": 30,
                     "flagAnchorLanceLocal": [7.6, 0.6, 235.0],
                     "flagGravityBlend": 0.65, "deathFlagGravityBlend": 0.25,
                     "lanceMinimumTipZ": 45.0, "deathMinimumTipZ": 60.0,
                     "attackMinimumTipZ": 135.0,
                     "bootScale": 0.85, "smoothFactor": 0.08,
                     "flagMaterialPolicy": "neutral-white-cross-uvmask-v2",
                     "shieldMaterialPolicy": "face-neutral-uvmask-v1"},
        "sourceHashes": sources, "codeHashes": code_hashes,
    }
    if opt.mode == "full":
        if opt.art_qa is None:
            raise ValueError("Full target job requires separately recorded shield/direction/transition QA")
        art_qa_path = opt.art_qa.resolve()
        art = json.loads(art_qa_path.read_text(encoding="utf-8"))
        required = ("shieldTeamMaterialValidated", "nativeDirectionsReviewed",
                    "guardAttackBoundaryReviewed", "coOrbitLightingReviewed",
                    "v2IdleTeamCrossValidated", "v2AttackContinuityReviewed",
                    "v2DeathAboveGroundReviewed", "knightTargetExactPhasesGeometryPreflightPassed")
        if art.get("schema") != "hobilar-knight-target-v2-art-qa-v1" or \
           str(art.get("targetPlanSha256", "")).lower() != sources["plan"]["sha256"] or \
           any(art.get("gates", {}).get(name) is not True for name in required):
            raise ValueError("Full target art/direction/transition QA is incomplete")
        if art.get("artVariant") != job["artVariant"] or \
           any(art.get("settings", {}).get(name) != value
               for name, value in job["settings"].items()
               if name in art.get("settings", {})):
            raise ValueError("V2 art QA recipe differs from the frozen job")
        for name, item in art.get("evidence", {}).items():
            evidence_file = ROOT / item["path"]
            if not evidence_file.is_file() or sha256(evidence_file) != item["sha256"]:
                raise ValueError(f"V2 art QA evidence changed: {name}")
        coverage = json.loads((ROOT / art["evidence"]["v2ExactGeometryCoverage"]["path"])
                              .read_text(encoding="utf-8"))
        if coverage.get("status") != "PASS exact Knight target geometry" or \
           coverage.get("coveredRenderKeys") != 944 or \
           coverage.get("distinctPhasesEvaluated") != 118 or \
           coverage.get("lowestFlagWorldZ", -1) <= 0:
            raise ValueError("Every exact target phase must clear world ground")
        job["fullArtQaFile"] = str(art_qa_path)
        job["fullArtQaSha256"] = sha256(art_qa_path)
    if not opt.execute:
        print(json.dumps({"mode": "read-only dry-run", "candidate": str(candidate),
                          "targetSlots": 2080, "uniqueDirectRenders": 944,
                          "selectedSmokeSlots": smoke_slots, "selectedSmokeKeys": smoke_keys,
                          "jobMode": opt.mode, "sourceCount": len(sources),
                          "codeCount": len(code_hashes)}, indent=2))
        return
    job_path = candidate / "job.json"
    if candidate.exists():
        if not opt.resume:
            raise FileExistsError(candidate)
        old = json.loads(job_path.read_text(encoding="utf-8"))
        if old != job:
            raise ValueError("Resume rejected: frozen target plan, art, code or mode changed")
    else:
        if opt.resume:
            raise FileNotFoundError("Cannot resume missing target candidate")
        candidate.mkdir(parents=True)
        write_json_atomic(job_path, job)
    print(json.dumps({"job": str(job_path), "mode": opt.mode,
                      "targetSlots": 2080, "uniqueDirectRenders": 944,
                      "smokeKeys": smoke_keys, "resume": opt.resume}, indent=2))


if __name__ == "__main__":
    main()
