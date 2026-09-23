"""Small exact-phase death and stationary-attack motion audit for Knight art.

This is an offline visual QA strip, not production slot output. It covers a
front-quarter and a flank death, plus start/hit/recovery attack phases.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_boundary_shared", ROOT / "scripts/render-hobilar-knight-boundary.py")
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)
target, base, motion = boundary.target, boundary.base, boundary.motion

# Death native block has 24 exact phases; stationary attack has 18. Use both
# endpoint poses, three interior death landmarks, and five attack landmarks.
SELECTION = [
    ("death quarter", 0, [0, 8, 16, 22, 23], 1440),
    ("death flank", 1, [0, 8, 16, 22, 23], 1440),
    ("attack flank", 1, [0, 4, 8, 12, 17], 576),
]


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", type=Path,
                        default=ROOT / "output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json")
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    if base.game_running():
        raise RuntimeError("SHCDE is running; defer bounded action strip")
    plan_path = opt.plan.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["schema"] != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Expected corrected 2,080-slot Knight plan")
    records = {item["sprite"]: item for item in plan["records"]}
    selected = []
    for section, facing, phases, base_index in SELECTION:
        for phase in phases:
            record = records[f"body_knight-{base_index + 8 * phase + facing}"]
            expected_clip = "lc_death" if base_index == 1440 else "lc_stationary_attack"
            expected_denominator = 23 if base_index == 1440 else 17
            if record["donorClip"] != expected_clip or record["nativeFacing"] != facing:
                raise ValueError(f"Unexpected plan action or heading: {record['sprite']}")
            if target.exact_fraction(record) != Fraction(phase, expected_denominator):
                raise ValueError(f"Unexpected target phase: {record['sprite']}")
            selected.append((section, phase, record))
    out.mkdir(parents=True)
    rows = []
    for clip in ("lc_death", "lc_stationary_attack"):
        camera, lights, bases, rig, groups, registration, timelines, freeze_horse = boundary.setup_action(plan, clip)
        for section, phase, record in (item for item in selected if item[2]["donorClip"] == clip):
            fraction = target.exact_fraction(record)
            target.assert_source_frames(record, timelines, fraction, freeze_horse)
            orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
            for obj in [camera] + lights:
                obj.matrix_world = orbit @ bases[obj.name]
            bpy.context.view_layer.update()
            timeline = 1 + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            bpy.context.scene.frame_set(whole, subframe=float(timeline - whole))
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Detached pennant in {record['sprite']}")
            pivot = world_to_camera_view(bpy.context.scene, camera, Vector(record["groundAnchorWorld"]))
            expected = record["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Shifted ground anchor in {record['sprite']}")
            shield_points = motion.mesh_vertices(groups["shield"])
            shield_center = sum(shield_points, Vector()) / len(shield_points)
            shield_local_x = (rig.matrix_world.inverted() @ shield_center).x
            if shield_local_x <= 0:
                raise RuntimeError(f"Shield left rider's left arm in {record['sprite']}")
            path = out / f"{record['sprite']}.png"
            base.render_png(path)
            rows.append({"section": section, "phase": phase,
                         "sprite": record["sprite"], "donorClip": clip,
                         "nativeFacing": record["nativeFacing"],
                         "donorDirection": record["donorDirection"],
                         "targetPhaseFraction": record["targetPhaseFraction"],
                         "image": path.name, "sha256": target.sha256(path),
                         "pivotBottomOrigin": [pivot.x, pivot.y],
                         "shieldRigLocalX": shield_local_x,
                         "pennantRootError": pennant["rootError"]})
    order = {(section, phase): n for n, (section, _, phases, _) in enumerate(SELECTION)
             for phase in phases}
    rows.sort(key=lambda row: order[row["section"], row["phase"]])
    (out / "manifest.json").write_text(json.dumps({
        "schema": "hobilar-knight-action-strip-v1", "status": "bounded visual QA only",
        "sourcePlan": str(plan_path), "sourcePlanSha256": target.sha256(plan_path),
        "cameraElevationDegrees": 30, "cyclesSamples": 16,
        "nativeDisplayPixelsPerUnit": 64, "candidatePixelsPerUnit": 82,
        "sections": [item[0] for item in SELECTION], "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_KNIGHT_ACTION_STRIP=" + str(out / "manifest.json"))


if __name__ == "__main__":
    main()
