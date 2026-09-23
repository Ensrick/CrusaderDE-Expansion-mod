"""Render a v2 Hobilar UI portrait from the same SH2 sources as the world atlas.

This is UI art only. It does not change the frozen world-sprite job, atlas,
native frame mapping or game. Run in hidden Blender against that frozen job:

  blender --background --factory-startup --threads 2 --python scripts/render-hobilar-v2-portrait-pose.py -- --candidate output/sh2-hobilar/candidates/<frozen-v2-job> --out output/sh2-hobilar/portrait-pose-<fresh> --phase 4 --yaw 300 --forward-lean 0.2

The spear is held at the donor Prop1 hand socket but aimed upward for a tall
Barracks silhouette. The horse/rider/cloth are the real donor meshes and action.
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
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
target_spec = importlib.util.spec_from_file_location(
    "hobilar_knight_v2_target_helpers", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(target_spec)
target_spec.loader.exec_module(target)
proof, sample, motion, base, art = target.proof, target.sample, target.motion, target.base, target.art
from hobilar_flag_mount import FlagRegistration  # noqa: E402
import hobilar_mount  # noqa: E402


# Measured from the donor lance's rear (+Y) shaft edge at local Z=212, below
# the spearhead base at Z=225. The frozen world atlas still uses its job anchor.
PORTRAIT_BACK_SHAFT_ANCHOR = Vector((7.75, 4.46, 212.0))


def mount_upright_lance(rider_rig, lance_objects, forward_lean: float,
                        length_factor: float) -> dict:
    bone = rider_rig.pose.bones.get("Bip01 Prop1")
    if bone is None:
        raise RuntimeError("Missing Hobilar hand prop socket")
    head = rider_rig.matrix_world @ bone.head
    # The model's forward axis is -Y. A near-vertical shaft can remain in the
    # actual hand while avoiding the extreme horizontal width of world poses.
    desired = Vector((0, -forward_lean, 1)).normalized()
    rotation = Vector((0, 0, 1)).rotation_difference(desired).to_matrix().to_4x4()
    placement = Matrix.Translation(head) @ rotation
    length = Matrix.Scale(length_factor, 4, Vector((0, 0, 1)))
    meshes = [obj for obj in lance_objects if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Expected one donor spear mesh")
    for obj in meshes:
        obj.matrix_world = placement @ length @ obj.matrix_world
        obj.parent = rider_rig
        obj.parent_type = "BONE"
        obj.parent_bone = "Bip01 Prop1"
        obj.matrix_parent_inverse = (rider_rig.matrix_world @ bone.matrix).inverted()
    bpy.context.view_layer.update()
    return {"socket": "Bip01 Prop1", "worldTipDirection": list(desired),
            "portraitLengthFactor": length_factor}


def turn_pennant_around_lance(registration: FlagRegistration,
                             flag: list[bpy.types.Object], degrees: float) -> dict:
    """Rotate the portrait cloth around its tie point without moving it off the shaft.

    Positive angles follow Blender's right-hand convention around the spear's
    tip axis. Looking down from the tip, a negative angle is clockwise.
    """
    root, _ = registration._flag_root_tip()
    axis = (registration.lance_mesh.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    turn = (Matrix.Translation(root) @ Matrix.Rotation(math.radians(degrees), 4, axis) @
            Matrix.Translation(-root))
    for obj in flag:
        obj.matrix_world = turn @ obj.matrix_world
    bpy.context.view_layer.update()
    after, _ = registration._flag_root_tip()
    target = registration.lance_mesh.matrix_world @ registration.anchor_local
    error = (after - target).length
    if error > 0.05:
        raise RuntimeError(f"Twisted portrait pennant lost spear attachment: {error}")
    return {"degrees": degrees, "axis": list(axis), "rootError": round(error, 5)}


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--phase", type=int, choices=range(18), default=4)
    parser.add_argument("--yaw", type=float, default=300.0)
    parser.add_argument("--elevation", type=float, default=30.0)
    parser.add_argument("--forward-lean", type=float, default=0.2)
    parser.add_argument("--lance-length", type=float, default=1.0)
    parser.add_argument("--flag-turn-degrees", type=float, default=0.0)
    parser.add_argument("--flag-anchor", choices=("job", "shaft-back"), default="job")
    parser.add_argument("--flag-trailing", action="store_true")
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or not out.name.startswith("portrait-pose-"):
        raise ValueError("Output must be a fresh output/sh2-hobilar/portrait-pose-* directory")
    if out.exists():
        raise FileExistsError(out)
    if (not 0 <= opt.yaw < 360 or not 10 <= opt.elevation <= 40 or
            not 0 <= opt.forward_lean <= 0.6 or not 0.5 <= opt.lance_length <= 1.0 or
            not -180 <= opt.flag_turn_degrees <= 180):
        raise ValueError("Portrait camera, spear lean or pennant turn outside review range")
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing portrait render")

    candidate = opt.candidate.resolve()
    candidate_root = (ROOT / "output/sh2-hobilar/candidates").resolve()
    if not candidate.is_relative_to(candidate_root):
        raise ValueError("Candidate must be within output/sh2-hobilar/candidates")
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if (job.get("schema") != "hobilar-knight-target-job-v1" or
            job.get("mode") != "full" or
            job.get("artVariant") != "hobilar-v2-white-cross-tip-banner"):
        raise ValueError("Portrait must inherit the frozen full v2 target source")
    for name, digest in job["codeHashes"].items():
        if target.sha256(ROOT / name) != digest:
            raise ValueError(f"Frozen world pipeline changed: {name}")
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])) != entry["sha256"]:
            raise ValueError(f"Donor source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(row for row in batch["actions"] if row["name"] == "lc_stationary_attack")
    files = plan["donorFiles"]["lc_stationary_attack"]
    geometry = plan["geometry"]

    sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore  # noqa: E402
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera_recipe = target.camera_settings(plan)
    camera = sample.setup_camera(camera_recipe)
    camera_target = Vector(camera_recipe["settings"]["cameraTargetWorld"])
    distance = 750.0
    camera.location = camera_target + Vector((0, -distance,
                                              distance * math.tan(math.radians(opt.elevation))))
    camera.rotation_euler = (camera_target - camera.location).to_track_quat("-Z", "Y").to_euler()
    proof.configure_cycles(job["settings"]["cyclesSamples"])
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    orbit = Matrix.Rotation(math.radians(opt.yaw), 4, "Z")
    for obj in [camera] + lights:
        obj.matrix_world = orbit @ obj.matrix_world
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    sample.assign_action(rig)
    sample.assign_action(motion.rig_of(horse, "horse"), freeze="freeze" in action["horseTiming"])
    sample.assign_action(motion.rig_of(flag, "flag"))
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    boot_audit = art.taper_boots(rider_mesh, job["settings"]["bootScale"])
    smoothing = [art.smooth_mesh(obj, job["settings"]["smoothFactor"])
                 for group in (rider, horse) for obj in group if obj.type == "MESH"]
    timeline = Fraction(1, 1) + 100 * Fraction(opt.phase, 17)
    whole = timeline.numerator // timeline.denominator
    bpy.context.scene.frame_set(whole, subframe=float(timeline - whole))
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    spear = mount_upright_lance(rig, lance, opt.forward_lean, opt.lance_length)
    anchor = (PORTRAIT_BACK_SHAFT_ANCHOR if opt.flag_anchor == "shaft-back" else
              Vector(job["settings"]["flagAnchorLanceLocal"]))
    if opt.flag_anchor == "shaft-back":
        # The surface edge is interpolated between donor lance vertices 0 and
        # 4. Refuse a changed model rather than letting the tie float in air.
        shaft = next(obj for obj in lance if obj.type == "MESH")
        low, high = (shaft.data.vertices[i].co for i in (0, 4))
        t = (anchor.z - low.z) / (high.z - low.z)
        surface = low.lerp(high, t)
        if not 0 <= t <= 1 or (anchor - surface).length > 0.3:
            raise RuntimeError("Portrait back-shaft anchor no longer lies on the donor spear")
    registration = FlagRegistration(flag, lance, anchor_local=anchor)
    pennant = registration.align_current_frame(rotate_trailing=opt.flag_trailing)
    if pennant["rootError"] > 0.05:
        raise RuntimeError(f"Detached portrait pennant: {pennant}")
    hang = art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"])
    pennant_turn = turn_pennant_around_lance(registration, flag, opt.flag_turn_degrees)
    root = registration.lance_mesh.matrix_world @ registration.anchor_local
    scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ Matrix.Translation(-root)
    for obj in flag:
        obj.matrix_world = scale @ obj.matrix_world
    bpy.context.view_layer.update()
    scaled_root, _ = registration._flag_root_tip()
    if (scaled_root - root).length > 0.05:
        raise RuntimeError("Portrait pennant lost its spear attachment")

    texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
    uv_mask = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_neutral_materials(groups, texture, uv_mask)
    target.apply_shield_material_policy(groups, job, "beauty")
    art.set_white_flag(flag)
    beauty = base.snapshot_materials(groups)
    proof.set_mask_materials(groups, uv_mask)
    target.apply_shield_material_policy(groups, job, "mask")
    art.select_flag_cross(flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
    mask = base.snapshot_materials(groups)
    scene = bpy.context.scene
    scene.render.resolution_x = plan["camera"]["canvasPixels"]
    scene.render.resolution_y = plan["camera"]["canvasPixels"]
    scene.render.resolution_percentage = 100
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    out.mkdir(parents=True)
    color_path, mask_path = out / "neutral-color.png", out / "team-mask.png"
    base.restore_materials(groups, beauty)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = job["settings"]["look"]
    base.render_png(color_path)
    base.restore_materials(groups, mask)
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    base.render_png(mask_path)
    (out / "manifest.json").write_text(json.dumps({
        "schema": "hobilar-v2-portrait-pose-v1",
        "purpose": "Barracks icon-only actual SH2 3D pose; world atlas unchanged",
        "sourceJob": str(job_path), "sourceJobSha256": target.sha256(job_path),
        "action": "lc_stationary_attack", "phase": [opt.phase, 17],
        "cameraElevationDegrees": opt.elevation,
        "cameraYawDegrees": opt.yaw, "forwardLean": opt.forward_lean,
        "flagTrailing": opt.flag_trailing, "flagTurn": pennant_turn,
        "flagAnchorPolicy": opt.flag_anchor, "flagAnchorLanceLocal": list(anchor),
        "spear": spear, "pennant": pennant,
        "flagHang": hang, "bootTaper": boot_audit, "smoothing": smoothing,
        "outputs": {
            "color": {"file": color_path.name, "sha256": target.sha256(color_path)},
            "mask": {"file": mask_path.name, "sha256": target.sha256(mask_path)}
        }
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_PORTRAIT_POSE=" + str(out / "manifest.json"), flush=True)


if __name__ == "__main__":
    main()
