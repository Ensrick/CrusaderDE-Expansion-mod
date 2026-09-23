"""UNIT-05m/p: single-frame previews of all eight Hobilar coat/pennant variants on the real model.

Blender --background only. Uses the frozen v2 Knight target job (the installed walk art) for the
scene, rig, camera, lights and pennant registration, then applies each variant with
scripts/hobilar_variants.py: ART-HOB-004 coat texture and pennant on/off. Pose is NOT the
UNIT-05l carry pose; this preview judges coats and the plain-vs-pennant look only.
Writes color/<key>/<variant>.png and mask/<key>/<variant>_m.png to a fresh --out directory.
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
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location("hobilar_target_v2", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(target)
base, proof, sample, motion, art = target.base, target.proof, target.sample, target.motion, target.art
import hobilar_mount  # noqa: E402
import hobilar_variants  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402

JOB = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json"


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keys", default="lc_walk_d06_q000-001,lc_walk_d02_q000-001")
    parser.add_argument("--samples", type=int, default=32)
    return parser.parse_args(argv)


def main() -> None:
    opt = arguments()
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing variant preview")
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite {out}")
    variants = [hobilar_variants.resolve(name) for name in hobilar_variants.NAMES]
    job = json.loads(JOB.read_text(encoding="utf-8"))
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    keys = [key.strip() for key in opt.keys.split(",") if key.strip()]
    records = {}
    for record in plan["records"]:
        if record["renderKey"] in keys and record["renderKey"] not in records:
            records[record["renderKey"]] = record
    if set(records) != set(keys) or len({r["donorClip"] for r in records.values()}) != 1:
        raise ValueError("Preview keys must exist in the plan and share one donor clip")
    action_name = next(iter(records.values()))["donorClip"]
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(item for item in batch["actions"] if item["name"] == action_name)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(opt.samples)
    bpy.context.scene.render.threads_mode = "FIXED"
    bpy.context.scene.render.threads = 2
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files, geometry = plan["donorFiles"][action_name], plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    freeze_horse = "freeze" in action["horseTiming"]
    sample.assign_action(rig, repeats=2 if action_name == "lc_idle_1" else 1)
    sample.assign_action(motion.rig_of(horse, "horse"), freeze=freeze_horse)
    sample.assign_action(motion.rig_of(flag, "flag"))
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    art.taper_boots(rider_mesh, job["settings"]["bootScale"])
    for group in (rider, horse):
        for obj in group:
            if obj.type == "MESH":
                art.smooth_mesh(obj, job["settings"]["smoothFactor"])
    scene = bpy.context.scene
    scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    lance_bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
    registration = FlagRegistration(flag, lance, anchor_local=Vector(job["settings"]["flagAnchorLanceLocal"]))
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
    report = {"schema": "hobilar-variant-preview-v1", "job": str(JOB), "action": action_name,
              "samples": opt.samples, "pose": "frozen v2 (installed walk art), not UNIT-05l",
              "variants": [v["record"] for v in variants], "renders": []}
    for key, record in records.items():
        for obj in lance:
            if obj.type == "MESH":
                obj.matrix_basis = lance_bases[obj.name].copy()
        orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ bases[obj.name]
        bpy.context.view_layer.update()
        fraction = target.exact_fraction(record)
        timeline = Fraction(1, 1) + 100 * fraction
        whole = timeline.numerator // timeline.denominator
        scene.frame_set(whole, subframe=float(timeline - whole))
        art.lift_lance_about_grip(lance, job["settings"]["lanceMinimumTipZ"])
        pennant = registration.align_current_frame(rotate_trailing=False)
        art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"])
        scale = job["settings"]["pennantScale"]
        root = registration.lance_mesh.matrix_world @ registration.anchor_local
        transform = Matrix.Translation(root) @ Matrix.Scale(scale, 4) @ Matrix.Translation(-root)
        for obj in flag:
            obj.matrix_world = transform @ obj.matrix_world
        bpy.context.view_layer.update()
        for variant in variants:
            base.restore_materials(groups, beauty)
            applied = hobilar_variants.apply_variant(groups, variant)
            color = out / "color" / key / f"{variant['name']}.png"
            mask_path = out / "mask" / key / f"{variant['name']}_m.png"
            color.parent.mkdir(parents=True, exist_ok=True)
            mask_path.parent.mkdir(parents=True, exist_ok=True)
            scene.view_settings.view_transform = "Standard"
            scene.view_settings.look = "Medium High Contrast"
            base.render_png(color)
            base.restore_materials(groups, mask)
            hobilar_variants.apply_variant(groups, variant)
            scene.view_settings.view_transform = "Raw"
            scene.view_settings.look = "None"
            base.render_png(mask_path)
            report["renders"].append({"key": key, "variant": variant["name"], "applied": applied,
                                      "pennantRootError": pennant["rootError"],
                                      "color": str(color), "mask": str(mask_path)})
            print(f"HOBILAR_VARIANT_PREVIEW={key}/{variant['name']}", flush=True)
    (out / "preview.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
