"""Bounded visual proof of Knight state-3 guard/attack shared-slot boundary.

Renders exactly five corrected-plan Hobilar target records at their exact
rational donor times. This diagnoses a native index collision; it is not an
atlas, game install, or a claim that the collision has been fixed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_target_boundary_helpers", ROOT / "scripts/render-hobilar-knight-target.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
base, proof, sample, motion = target.base, target.proof, target.sample, target.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


# The last real state-3 request for facing 7 is 568, then 576. The latter is
# also authored stationary-attack phase 0 / facing 0. Include same-facing 575,
# 583, and 591 as context. Both normal and odd-family ids alias these poses.
SLOTS = [568, 575, 576, 583, 591]
LABELS = [
    "state3 facing7: penultimate request 568",
    "guard facing7: authored last phase 575",
    "state3 facing7: final request 576 (shared)",
    "attack facing7: first phase 583",
    "attack facing7: next phase 591",
]


def setup_action(plan: dict, clip: str):
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    try:
        io_scene_gr2.register()
    except Exception:
        pass
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(16)
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files = plan["donorFiles"][clip]
    geometry = plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(item for item in batch["actions"] if item["name"] == clip)
    freeze_horse = "freeze" in action["horseTiming"]
    timelines = {
        "rider": sample.assign_action(rig, repeats=2 if clip == "lc_idle_1" else 1),
        "horse": sample.assign_action(motion.rig_of(horse, "horse"), freeze=freeze_horse),
        "flag": sample.assign_action(motion.rig_of(flag, "flag")),
    }
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    registration = FlagRegistration(flag, lance)
    rider_art = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1"
    proof.set_neutral_materials(groups, rider_art / "hobilar-neutral-diffuse.png",
                                rider_art / "hobilar-front-cross-uvmask.png")
    shield_art = json.loads((ROOT / "output/sh2-hobilar/shield-team-candidate-20260922/manifest.json")
                            .read_text(encoding="utf-8"))
    job = {"settings": {"shieldMaterialPolicy": "face-neutral-uvmask-v1"}, "sourceHashes": {
        "shieldNeutralDiffuse": {"path": shield_art["files"]["neutralDiffuse"]["path"]},
        "shieldFaceUvMask": {"path": shield_art["files"]["faceUvMask"]["path"]},
    }}
    target.apply_shield_material_policy(groups, job, "beauty")
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    return camera, lights, bases, rig, groups, registration, timelines, freeze_horse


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
        raise RuntimeError("SHCDE is running; defer bounded Knight boundary proof")
    plan_path = opt.plan.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["schema"] != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Expected complete corrected Knight plan")
    records = {item["sprite"]: item for item in plan["records"]}
    selected = [records[f"body_knight-{number}"] for number in SLOTS]
    if [item["donorDirection"] for item in selected] != [5, 4, 5, 4, 4]:
        raise ValueError("Boundary proof requires corrected native-facing map")
    out.mkdir(parents=True)
    rows = []
    for clip in dict.fromkeys(item["donorClip"] for item in selected):
        camera, lights, bases, rig, groups, registration, timelines, freeze_horse = setup_action(plan, clip)
        for record in (item for item in selected if item["donorClip"] == clip):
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
                raise RuntimeError(f"Detached pennant: {record['sprite']}")
            pivot = world_to_camera_view(bpy.context.scene, camera, Vector(record["groundAnchorWorld"]))
            expected = record["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Shifted anchor: {record['sprite']}")
            points = motion.mesh_vertices(groups["shield"])
            shield_center = sum(points, Vector()) / len(points)
            if (rig.matrix_world.inverted() @ shield_center).x <= 0:
                raise RuntimeError(f"Shield left rider's left arm: {record['sprite']}")
            path = out / f"{record['sprite']}.png"
            base.render_png(path)
            rows.append({"sprite": record["sprite"], "nativeFacing": record["nativeFacing"],
                         "donorClip": clip, "donorDirection": record["donorDirection"],
                         "renderKey": record["renderKey"],
                         "targetPhaseFraction": record["targetPhaseFraction"],
                         "image": path.name, "sha256": target.sha256(path),
                         "pivotBottomOrigin": [pivot.x, pivot.y], "pennantRootError": pennant["rootError"]})
    rows.sort(key=lambda item: SLOTS.index(int(item["sprite"].split("-")[1])))
    (out / "manifest.json").write_text(json.dumps({
        "schema": "hobilar-knight-state3-boundary-proof-v1", "status": "diagnostic only",
        "sourcePlan": str(plan_path), "sourcePlanSha256": target.sha256(plan_path),
        "state3Facing": 7, "state3LastRequestedIndices": [568, 576],
        "sharedSlotProblem": "576 is also stationary-attack phase0/facing0; static atlas cannot encode both",
        "labels": LABELS, "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_KNIGHT_BOUNDARY=" + str(out / "manifest.json"))


if __name__ == "__main__":
    main()
