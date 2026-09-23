"""Plan every SH2 Hobilar action/facing frame without rendering or installing it.

This is a candidate plan, not a game atlas. Production is gated on spear/banner
attachment, beauty/mask agreement, native Knight scale comparison, and DE action
mapping. The plan makes timing and ground pivots explicit for a bounded preview.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MOTION_PROOF = ROOT / "output/sh2-hobilar/motion-proof-20260922-222322/motion-proof.json"
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
LOOPS = {"lc_idle_1", "lc_walk", "lc_canter", "lc_canter_lance_down"}
EXPECTED = {
    "lc_idle_1", "lc_walk", "lc_canter", "lc_canter_lower_lance",
    "lc_canter_lance_down", "lc_canter_raise_lance", "lc_canter_attack",
    "lc_stationary_attack", "lc_stationary_attack_left",
    "lc_stationary_attack_right", "lc_walk_attack", "lc_rear_up", "lc_death",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_frame(frame_range: list[float], fraction: float) -> float:
    return round(frame_range[0] + min(1.0, max(0.0, fraction)) *
                 (frame_range[1] - frame_range[0]), 6)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--proof", type=Path, default=MOTION_PROOF)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--fps", type=int, default=16)
    opt = p.parse_args()
    proof_path = opt.proof.resolve()
    out = opt.out.resolve()
    if not 8 <= opt.fps <= 60:
        raise ValueError("Candidate FPS must be 8..60")
    if out.exists():
        raise FileExistsError(out)
    proof = json.loads(proof_path.read_text(encoding="utf-8"))
    actions = proof["actions"]
    if len(actions) != 13 or {a["riderClip"] for a in actions} != EXPECTED:
        raise ValueError("Motion proof does not cover exactly the 13 expected rider actions")

    # Same 30-degree orthographic elevation and render pixels/donor-unit as the
    # approved Ranger recipe. The mount's camera target and PPU remain candidate
    # values pending an equal-scale native DE Knight comparison.
    canvas = 512
    ortho = canvas * 366 / 192
    camera_target = [0.0, 0.0, 240.0]
    anchor = [0.0, 0.0, 0.0]
    # Camera looks from -Y at elevation 30. The root pivot is deliberately a
    # fixed model point: crop/packing later must preserve its projected value.
    pivot_bottom_y = 0.5 - camera_target[2] * math.cos(math.radians(30)) / ortho
    settings = {
        "cameraType": "orthographic", "cameraElevationDegrees": 30,
        "turntableDegrees": [45 * i for i in range(8)],
        "cameraTargetWorld": camera_target, "groundAnchorWorld": anchor,
        "groundAnchorStatus": "provisional SH2 common model origin; compare with native DE Knight",
        "canvasPixels": canvas, "orthoScale": ortho,
        "renderPixelsPerDonorUnit": 192 / 366,
        "candidatePixelsPerUnit": 82,
        "groundPivotBottomOriginNormalized": [0.5, pivot_bottom_y],
        "candidateFramesPerSecond": opt.fps,
        "directionMappingStatus": "turntable d0..d7 only; native DE direction index not yet mapped",
    }
    output = {
        "schema": "hobilar-batch-plan-v1",
        "sourceMotionProof": str(proof_path),
        "sourceMotionProofSha256": sha256(proof_path),
        "status": "candidate; full render blocked pending spear/flag attachment and team-mask validation",
        "settings": settings,
        "geometry": {
            "rider": str(SH2 / "models/light_cavalry.high.GR2"),
            "horse": str(SH2 / "animals/horse_light_cavalry.GR2"),
            "lance": str(SH2 / "models/light_cavalry_lance.GR2"),
            "shield": str(SH2 / "models/light_cavalry_shield.GR2"),
        },
        "actions": [],
        "frames": [],
        "gates": {
            "spearAndPennantMountedEveryAction": False,
            "frontOnlyCrossAndBannerMaskValidated": False,
            "nativeKnightScaleAndPivotCompared": False,
            "DEMountedCarrierActionMapVerified": False,
        },
    }
    for action in actions:
        rider_name = action["riderClip"]
        sources = action["source"]
        rider_duration = float(sources["rider"]["durationSeconds"])
        flag_duration = float(sources["flag"]["durationSeconds"])
        horse_duration = float(sources["horse"]["durationSeconds"])
        if min(rider_duration, flag_duration, horse_duration) <= 0:
            raise ValueError(f"Invalid donor duration for {rider_name}")
        for kind, clip, location in (
            ("rider", rider_name, SH2 / "animations/soldier" / f"{rider_name}.GR2"),
            ("horse", action["horseClip"], SH2 / "animals" / f"{action['horseClip']}.GR2"),
            ("flag", action["flagClip"], SH2 / "models" / f"{action['flagClip']}.GR2"),
        ):
            if not location.is_file():
                raise FileNotFoundError(f"{kind} donor clip: {location}")
        if rider_name == "lc_idle_1":
            duration = flag_duration
            rider_rule = "repeat rider twice, stretched 2.6% to fit one pennant cycle; provisional"
            horse_rule = "stretch one horse idle hoof cycle over pennant cycle; provisional"
        else:
            duration = rider_duration
            rider_rule = "single source action"
            horse_rule = ("freeze horse idle at source frame 12; provisional" if
                          sources["horse"]["mapping"] == "freeze" else "phase matched")
            if abs(flag_duration - duration) > 0.03:
                raise ValueError(f"Unexpected rider/flag timing mismatch in {rider_name}")
        loop = rider_name in LOOPS
        count = max(2, math.ceil(duration * opt.fps))
        if not loop:
            count += 1  # Include the exact final corpse/recovery/transition pose.
        item = {
            "name": rider_name, "horseClip": action["horseClip"],
            "flagClip": action["flagClip"], "durationSeconds": duration,
            "loop": loop, "samplesPerFacing": count,
            "riderTiming": rider_rule, "horseTiming": horse_rule,
            "flagTiming": "single source action",
            "hitTimeSeconds": None,
            "hitTimeStatus": "unmeasured in donor pose; map explicitly before runtime use",
            "sourceDurationSeconds": {k: sources[k]["durationSeconds"] for k in sources},
            "facingCount": 8,
        }
        output["actions"].append(item)
        for direction in range(8):
            for sample_index in range(count):
                t = min(duration, sample_index / opt.fps)
                if not loop and sample_index == count - 1:
                    t = duration
                if loop and t >= duration:
                    t = duration * (1 - 1e-6)
                if rider_name == "lc_idle_1":
                    rider_fraction = (2 * t / duration) % 1.0
                    horse_fraction = t / duration
                else:
                    rider_fraction = t / duration
                    horse_fraction = t / duration
                horse_fraction = 11.0 / (sources["horse"]["range"][1] - 1.0) if \
                    sources["horse"]["mapping"] == "freeze" else horse_fraction
                frame = {
                    "key": f"{rider_name}_d{direction:02d}_f{sample_index:03d}",
                    "action": rider_name, "direction": direction,
                    "turntableDegrees": direction * 45,
                    "sampleIndex": sample_index, "timeSeconds": round(t, 6),
                    "sourceFrames": {
                        "rider": source_frame(sources["rider"]["range"], rider_fraction),
                        "horse": source_frame(sources["horse"]["range"], horse_fraction),
                        "flag": source_frame(sources["flag"]["range"], t / duration),
                    },
                    "groundAnchorWorld": anchor,
                    "groundPivotBottomOriginNormalized": [0.5, pivot_bottom_y],
                    "candidateCanvas": canvas,
                    "candidateColorFile": f"{rider_name}_d{direction:02d}_f{sample_index:03d}.png",
                    "candidateMaskFile": f"{rider_name}_d{direction:02d}_f{sample_index:03d}_m.png",
                    "status": "planned; not rendered",
                }
                output["frames"].append(frame)
    output["plannedFrameCount"] = len(output["frames"])
    for kind, path in output["geometry"].items():
        if not Path(path).is_file():
            raise FileNotFoundError(f"{kind} donor model: {path}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"plan": str(out), "actions": len(output["actions"]),
                      "frames": output["plannedFrameCount"], "gates": output["gates"]}, indent=2))


if __name__ == "__main__":
    main()
