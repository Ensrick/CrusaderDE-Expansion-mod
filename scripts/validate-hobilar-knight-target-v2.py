"""Strict v2 art checkpoint audit after the shared 944/2,080 target validator.

Checks the white-cross near-tip banner, spear/cloth ground clearance, boot
topology, and action-specific pose policy in every direct target render.
Does not launch the game, pack, or install an atlas.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job.get("mode") != "full" or \
       job.get("artVariant") != "hobilar-v2-white-cross-tip-banner":
        raise AssertionError("Wrong frozen v2 art job")
    settings = job["settings"]
    expected = {"pennantScale": 0.65, "flagAnchorLanceLocal": [7.6, 0.6, 235.0],
                "flagGravityBlend": 0.65, "deathFlagGravityBlend": 0.25,
                "lanceMinimumTipZ": 45.0, "deathMinimumTipZ": 60.0,
                "attackMinimumTipZ": 135.0,
                "bootScale": 0.85, "smoothFactor": 0.08,
                "flagMaterialPolicy": "neutral-white-cross-uvmask-v2"}
    if any(settings.get(name) != value for name, value in expected.items()):
        raise AssertionError("Frozen v2 art recipe changed")
    for name in ("flagArtManifest", "flagCrossUvMask"):
        source = job["sourceHashes"][name]
        if sha256(Path(source["path"])) != source["sha256"]:
            raise AssertionError(f"Changed v2 pennant source: {name}")
    manifest = json.loads(Path(job["sourceHashes"]["flagArtManifest"]["path"])
                          .read_text(encoding="utf-8"))
    if manifest.get("schema") != "hobilar-v2-pennant-cross-uvmask-v1" or \
       manifest["mask"]["sha256"] != job["sourceHashes"]["flagCrossUvMask"]["sha256"]:
        raise AssertionError("V2 UV cross source does not match its manifest")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    keys = {record["renderKey"] for record in plan["records"]}
    if len(keys) != 944:
        raise AssertionError("Wrong target key count")
    original_validation = json.loads((candidate / "target-validation.json").read_text(encoding="utf-8"))
    if original_validation.get("status") != "pass" or \
       original_validation.get("uniqueRendersChecked") != 944 or \
       original_validation.get("nativeAliasesChecked") != 2080:
        raise AssertionError("Shared target validator must pass before v2 art audit")
    if {path.stem for path in (candidate / "raw/meta").glob("*.json")} != keys:
        raise AssertionError("V2 raw art metadata does not cover all 944 exact target keys")
    lowest_flag_z = float("inf")
    max_root_error = 0.0
    max_lance_pitch = 0.0
    by_action: dict[str, dict] = {}
    for key in sorted(keys):
        raw = json.loads((candidate / "raw/meta" / f"{key}.json").read_text(encoding="utf-8"))
        if raw.get("schema") != "hobilar-knight-target-raw-v1" or raw.get("renderKey") != key or \
           raw.get("jobSha256") != sha256(job_path) or raw.get("artVariant") != job["artVariant"]:
            raise AssertionError(f"{key}: wrong v2 raw checkpoint")
        clip = raw["donorClip"]
        desired_gravity = (settings["deathFlagGravityBlend"] if clip == "lc_death" else
                           settings["flagGravityBlend"])
        if raw.get("flagGravityBlend") != desired_gravity or raw.get("pennantScale") != 0.65:
            raise AssertionError(f"{key}: changed action pennant policy")
        flag_z = raw["flagWorldMinZ"]
        errors = [raw["pennant"]["rootError"], raw["flagHang"]["rootError"]]
        root_error = max(errors)
        if flag_z < -0.05 or root_error > .05:
            raise AssertionError(f"{key}: underground or detached pennant: z={flag_z}, e={root_error}")
        adjustment = raw["lanceAdjustment"]
        min_tip = (settings["attackMinimumTipZ"] if clip == "lc_stationary_attack" else
                   settings["deathMinimumTipZ"] if clip == "lc_death" else
                   settings["lanceMinimumTipZ"])
        if adjustment["tipAfter"][2] < min_tip - .05 or adjustment["gripError"] > .05:
            raise AssertionError(f"{key}: spearhead below floor or grip detached")
        taper = raw["bootTaper"]
        if taper["modifiedVerticesBySide"] != {"L": 30, "R": 30} or \
           taper["scaleAtFoot"] != .85 or taper["topologyAndSkinWeightsUnchanged"] is not True:
            raise AssertionError(f"{key}: rider boot edit differs")
        if len(raw["smoothing"]) < 2 or any(item["maxDisplacement"] > 1.5 for item in raw["smoothing"]):
            raise AssertionError(f"{key}: mesh smoothing escaped the 1.5-world-unit cap")
        lowest_flag_z = min(lowest_flag_z, flag_z)
        max_root_error = max(max_root_error, root_error)
        max_lance_pitch = max(max_lance_pitch, adjustment["rotationDegrees"])
        by_action.setdefault(clip, {"count": 0, "lowestFlagWorldZ": float("inf")})
        by_action[clip]["count"] += 1
        by_action[clip]["lowestFlagWorldZ"] = min(by_action[clip]["lowestFlagWorldZ"], flag_z)
    report = {"schema": "hobilar-knight-target-v2-art-validation-v1", "status": "pass",
              "jobSha256": sha256(job_path), "uniqueRendersChecked": len(keys),
              "lowestFlagWorldZ": lowest_flag_z, "maximumPennantRootError": max_root_error,
              "maximumLanceCorrectionDegrees": max_lance_pitch, "actions": by_action,
              "limitations": "Offline art/geometry validation; no installed-game QA"}
    path = candidate / "v2-art-validation.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old != report:
            raise FileExistsError("Existing v2 validation differs")
    else:
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
