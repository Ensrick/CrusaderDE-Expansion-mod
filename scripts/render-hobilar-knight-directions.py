"""Render eight SH2 Hobilar facings for a native Knight heading comparison.

Bounded 16-sample walk pose only. Camera/key/fill co-orbit; no atlas or game.
The provisional neutral shield-face art is included for visual consistency.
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


def import_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


target = import_script("hobilar_target_direction_helpers", ROOT / "scripts/render-hobilar-knight-target.py")
base, proof, sample, motion = target.base, target.proof, target.sample, target.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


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
        raise RuntimeError("SHCDE is running; defer even this bounded direction proof")
    plan = json.loads(opt.plan.resolve().read_text(encoding="utf-8"))
    if plan["schema"] != "hobilar-knight-target-plan-v1":
        raise ValueError("Wrong Knight target plan")
    out.mkdir(parents=True)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(16)
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    base_matrices = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    action = "lc_walk"
    geometry = plan["geometry"]
    files = plan["donorFiles"][action]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    sample.assign_action(rig)
    sample.assign_action(motion.rig_of(horse, "horse"))
    sample.assign_action(motion.rig_of(flag, "flag"))
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    registration = FlagRegistration(flag, lance)
    rider_art = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1"
    proof.set_neutral_materials(groups, rider_art / "hobilar-neutral-diffuse.png",
                                rider_art / "hobilar-front-cross-uvmask.png")
    shield_art = json.loads((ROOT / "output/sh2-hobilar/shield-team-candidate-20260922/manifest.json")
                            .read_text(encoding="utf-8"))
    job = {"mode": "smoke", "settings": {"shieldMaterialPolicy": "face-neutral-uvmask-v1"},
           "sourceHashes": {
               "shieldNeutralDiffuse": {"path": shield_art["files"]["neutralDiffuse"]["path"]},
               "shieldFaceUvMask": {"path": shield_art["files"]["faceUvMask"]["path"]},
           }}
    target.apply_shield_material_policy(groups, job, "beauty")
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.frame_set(1)
    rows = []
    for direction in range(8):
        rotation = Matrix.Rotation(math.radians(direction * 45), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = rotation @ base_matrices[obj.name]
        bpy.context.view_layer.update()
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > 0.05:
            raise RuntimeError(f"Detached flag on donor facing {direction}")
        pivot = world_to_camera_view(scene, camera, Vector(plan["camera"]["groundAnchorWorld"]))
        expected = plan["camera"]["groundPivotBottomOriginNormalized"]
        if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
            raise RuntimeError(f"Pivot shifted on donor facing {direction}")
        image_path = out / f"hobilar-walk-d{direction:02d}.png"
        base.render_png(image_path)
        rows.append({"donorDirection": direction, "image": image_path.name,
                     "pivotBottomOrigin": [pivot.x, pivot.y], "pennant": pennant})
    (out / "manifest.json").write_text(json.dumps({
        "schema": "hobilar-eight-direction-proof-v1",
        "status": "bounded donor heading comparison; candidate shield art; no atlas or game",
        "action": action, "targetPhaseFraction": {"numerator": 0, "denominator": 1},
        "cyclesSamples": 16, "cameraElevationDegrees": 30,
        "candidateNativeFacingToDonorDirection": [5, 6, 7, 0, 1, 2, 3, 4],
        "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_EIGHT_DIRECTIONS=" + str(out / "manifest.json"))


if __name__ == "__main__":
    main()
