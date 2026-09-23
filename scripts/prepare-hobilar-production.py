"""Validate and freeze a resumable first-pass Hobilar semantic render job.

Dry run is read-only. --execute requires recorded donor/art evidence, not native
Knight atlas mapping or a new user approval. Packing and install remain separate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEXTURE = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png"
DEFAULT_MASK = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png"
REQUIRED_GATES = (
    "approvedWhiteFrontCrossSource",
    "thirteenDonorActionsPaired",
    "boundedFlagAndShieldProofReviewed",
    "boundedTeamMaskAndCompactShadowPassed",
    "firstPassScaleLightingPennantSelected",
)
SCRIPTS = (
    "scripts/prepare-hobilar-production.py",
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
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--texture", type=Path, default=DEFAULT_TEXTURE)
    parser.add_argument("--uv-mask", type=Path, default=DEFAULT_MASK)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--pennant-scale", type=float, default=1.0)
    parser.add_argument("--ppu", type=float, default=82.0)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--gate-file", type=Path)
    opt = parser.parse_args()
    if not 8 <= opt.samples <= 256 or not 0.5 <= opt.pennant_scale <= 2.0 or not 32 <= opt.ppu <= 256:
        raise ValueError("samples must be 8..256, pennant scale 0.5..2, PPU 32..256")
    plan_path, candidate = opt.plan.resolve(), opt.candidate.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-batch-plan-v1" or len(plan.get("actions", [])) != 13:
        raise ValueError("Expected the 13-action Hobilar batch plan")
    if len(plan.get("frames", [])) != 1960 or plan.get("plannedFrameCount") != 1960:
        raise ValueError("Expected exactly 1,960 planned candidate frames")
    if len({frame["key"] for frame in plan["frames"]}) != 1960:
        raise ValueError("Duplicate frame keys in plan")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", candidate.name):
        raise ValueError("Candidate directory name must use letters, digits, hyphen or underscore")
    candidate_root = (ROOT / "output/sh2-hobilar/candidates").resolve()
    if not candidate.is_relative_to(candidate_root) or candidate == candidate_root:
        raise ValueError(f"Candidate must be a named directory under {candidate_root}")
    sources = {"plan": plan_path, "neutralDiffuse": opt.texture.resolve(), "frontCrossUvMask": opt.uv_mask.resolve(),
               "nativeHorseDiffuse": Path(plan["geometry"]["horse"]).parent / "horse_light_cavalry.dds",
               "nativeEquipmentDiffuse": Path(plan["geometry"]["rider"]).parent / "light_cavalry.dds"}
    for name, path in plan["geometry"].items():
        sources[f"geometry:{name}"] = Path(path).resolve()
    for action in plan["actions"]:
        for kind, path in (
            ("rider", Path(plan["geometry"]["rider"]).parent.parent / "animations/soldier" / f"{action['name']}.GR2"),
            ("horse", Path(plan["geometry"]["horse"]).parent / f"{action['horseClip']}.GR2"),
            ("flag", Path(plan["geometry"]["rider"]).parent / f"{action['flagClip']}.GR2"),
        ):
            sources[f"clip:{action['name']}:{kind}"] = path.resolve()
    source_hashes = {}
    for name, path in sources.items():
        if not path.is_file():
            raise FileNotFoundError(f"{name}: {path}")
        source_hashes[name] = {"path": str(path), "sha256": sha256(path)}
    code_hashes = {}
    for name in SCRIPTS:
        path = ROOT / name
        if not path.is_file():
            raise FileNotFoundError(path)
        code_hashes[name] = sha256(path)
    specification = {
        "schema": "hobilar-production-job-v1",
        "status": "first-pass semantic donor frames only; no native atlas, pack or install",
        "candidate": str(candidate),
        "plan": str(plan_path),
        "plannedFrames": 1960,
        "settings": {
            "cyclesSamples": opt.samples,
            "pennantScale": opt.pennant_scale,
            "pixelsPerUnit": opt.ppu,
            "facings": "camera, key, fill and shadow vector co-orbit about world Z; donor assembly remains fixed",
            "shadowGroups": ["rider", "horse", "shield"],
            "teamSelection": "front-only cross UV and all 18 pennant faces",
        },
        "sourceHashes": source_hashes,
        "codeHashes": code_hashes,
    }
    if not opt.execute:
        print(json.dumps({"mode": "dry-run; read-only", "candidate": str(candidate),
                          "actions": 13, "frames": 1960, "samples": opt.samples,
                          "pennantScale": opt.pennant_scale, "ppu": opt.ppu,
                          "missingGate": not bool(opt.gate_file),
                          "sourceCount": len(source_hashes), "codeCount": len(code_hashes)}, indent=2))
        return
    if opt.gate_file is None:
        raise ValueError("--execute requires --gate-file with recorded donor/art first-pass evidence")
    gates = json.loads(opt.gate_file.resolve().read_text(encoding="utf-8"))
    if gates.get("schema") != "hobilar-semantic-bake-evidence-v1" or str(gates.get("planSha256", "")).lower() != source_hashes["plan"]["sha256"]:
        raise ValueError("Gate file schema or plan SHA-256 mismatch")
    missing = [name for name in REQUIRED_GATES if gates.get("gates", {}).get(name) is not True]
    if missing:
        raise ValueError("First-pass semantic bake evidence is missing: " + ", ".join(missing))
    art = gates.get("artSettings", {})
    expected_art = {"cameraElevationDegrees": 30, "pixelsPerUnit": opt.ppu,
                    "look": "Medium High Contrast", "pennantScale": opt.pennant_scale,
                    "cyclesSamples": opt.samples, "flagRegistration": "translation-only",
                    "shadowGroups": ["rider", "horse", "shield"]}
    if any(art.get(key) != value for key, value in expected_art.items()):
        raise ValueError("Requested render settings differ from recorded first-pass art settings")
    if gates.get("sourceActionCount") != 13 or gates.get("plannedFrameCount") != 1960:
        raise ValueError("First-pass evidence does not record the complete donor action plan")
    evidence = gates.get("evidence", {})
    for name in ("motionProof", "batchSample", "rawMaskValidation", "finishedShadowValidation", "nativeScaleAudit",
                 "lightingLookAudit", "pennantSizeAudit"):
        entry = evidence.get(name)
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str) or not isinstance(entry.get("sha256"), str):
            raise ValueError(f"Missing recorded evidence: {name}")
        path = (ROOT / entry["path"]).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or sha256(path).lower() != entry["sha256"].lower():
            raise ValueError(f"First-pass evidence changed or is missing: {name}")
    specification["reviewGateFile"] = str(opt.gate_file.resolve())
    specification["reviewGateSha256"] = sha256(opt.gate_file.resolve())
    job_path = candidate / "job.json"
    if candidate.exists():
        if not opt.resume:
            raise FileExistsError("Candidate exists; use --resume only for the identical job")
        old = json.loads(job_path.read_text(encoding="utf-8"))
        if old != specification:
            raise ValueError("Resume rejected: plan, art, code, parameters or gate changed")
    else:
        if opt.resume:
            raise FileNotFoundError("Cannot resume a missing candidate")
        candidate.mkdir(parents=True)
        write_json_atomic(job_path, specification)
    print(json.dumps({"mode": "execute-enabled", "job": str(job_path),
                      "actions": 13, "frames": 1960, "resume": opt.resume}, indent=2))


if __name__ == "__main__":
    main()
