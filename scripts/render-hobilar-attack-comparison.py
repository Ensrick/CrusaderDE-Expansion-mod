"""Headless, read-only comparison of SH2 Hobilar idle and attack donor clips.

This is a bounded visual diagnostic. It never edits the frozen v2 job, target
plan, private atlas, runtime, or game installation. Run through the companion
PowerShell guard; the Blender script also refuses to render while SHCDE runs.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import site
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_attack_comparison_helpers", ROOT / "scripts/render-hobilar-v2-art-proof.py")
art = importlib.util.module_from_spec(spec)
spec.loader.exec_module(art)
target, base, proof, sample, motion = art.target, art.base, art.proof, art.sample, art.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


FROZEN_JOB_SHA256 = "59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8"
DEFAULT_JOB = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json"
CLIPS = (
    "lc_idle_1", "lc_stationary_attack", "lc_stationary_attack_left",
    "lc_stationary_attack_right", "lc_walk_attack", "lc_canter_attack",
)
DEFAULT_PHASES = (0, 3, 6, 9, 12, 15, 17)


def arguments() -> argparse.Namespace:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--job", type=Path, default=DEFAULT_JOB)
    parser.add_argument("--direction", type=int, default=6,
                        help="Camera-orbit donor direction, 0..7; 6 shows the lance flank")
    parser.add_argument("--phase-indices", default=",".join(map(str, DEFAULT_PHASES)),
                        help="Comma-separated native 18-phase indices, each 0..17")
    parser.add_argument("--samples", type=int, default=16)
    return parser.parse_args(args)


def verified_source(path: Path, expected: str, label: str) -> None:
    if not path.is_file() or target.sha256(path).lower() != expected.lower():
        raise ValueError(f"Frozen source missing or hash changed: {label}: {path}")


def load_frozen_sources(job_path: Path) -> tuple[dict, dict, dict, dict]:
    verified_source(job_path, FROZEN_JOB_SHA256, "v2 job")
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job["targetSlots"] != 2080:
        raise ValueError("Unexpected frozen v2 job schema/target count")
    for label, entry in job["sourceHashes"].items():
        verified_source(Path(entry["path"]), entry["sha256"], label)
    plan_path = Path(job["plan"])
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Unexpected exact Knight target plan")
    batch_path = Path(plan["sourcePaths"]["donorBatchPlan"])
    verified_source(batch_path, plan["sourceHashes"]["donorBatchPlanSha256"], "donor batch plan")
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    actions = {row["name"]: row for row in batch["actions"]}
    if any(clip not in actions or clip not in plan["donorFiles"] for clip in CLIPS):
        raise ValueError("Required SH2 donor clip missing from pinned plan")
    for kind, entry in plan["geometry"].items():
        verified_source(Path(entry["path"]), entry["sha256"], f"geometry:{kind}")
    for clip in CLIPS:
        for kind, entry in plan["donorFiles"][clip].items():
            verified_source(Path(entry["path"]), entry["sha256"], f"{clip}:{kind}")
    return job, plan, batch, actions


def render_clip(job: dict, plan: dict, action: dict, clip: str, phases: tuple[int, ...],
                direction: int, samples: int, out: Path) -> list[dict]:
    if base.game_running():
        raise RuntimeError("SHCDE is running; stop the offline comparison")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(samples)
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files, geometry = plan["donorFiles"][clip], plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    freeze_horse = "freeze" in action["horseTiming"]
    timelines = {
        "rider": sample.assign_action(rig, repeats=2 if clip == "lc_idle_1" else 1),
        "horse": sample.assign_action(motion.rig_of(horse, "horse"), freeze=freeze_horse),
        "flag": sample.assign_action(motion.rig_of(flag, "flag")),
    }
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    art.taper_boots(rider_mesh, job["settings"]["bootScale"])
    for group in (rider, horse):
        for obj in group:
            if obj.type == "MESH":
                art.smooth_mesh(obj, job["settings"]["smoothFactor"])
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    lance_basis = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
    registration = FlagRegistration(
        flag, lance, anchor_local=Vector(job["settings"]["flagAnchorLanceLocal"]))
    proof.set_neutral_materials(
        groups, Path(job["sourceHashes"]["neutralDiffuse"]["path"]),
        Path(job["sourceHashes"]["frontCrossUvMask"]["path"]))
    target.apply_shield_material_policy(groups, job, "beauty")
    art.set_white_flag(flag)
    orbit = Matrix.Rotation(math.radians(plan["camera"]["turntableDegrees"][direction]), 4, "Z")
    for obj in [camera] + lights:
        obj.matrix_world = orbit @ bases[obj.name]
    bpy.context.view_layer.update()
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = job["settings"]["look"]
    modes = (("installed-z135", 135.0), ("candidate-z45", 45.0)) if clip == "lc_stationary_attack" else \
            (("candidate-z45", 45.0),)
    rows = []
    for mode, minimum_tip_z in modes:
        for phase in phases:
            if base.game_running():
                raise RuntimeError("SHCDE started; stop the offline comparison")
            fraction = Fraction(phase, 17)
            for obj in lance:
                if obj.type == "MESH":
                    obj.matrix_basis = lance_basis[obj.name].copy()
            timeline = Fraction(1) + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            scene.frame_set(whole, subframe=float(timeline - whole))
            adjustment = art.lift_lance_about_grip(lance, minimum_tip_z)
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Pennant detached: {clip}, {mode}, phase {phase}")
            art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"])
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale = Matrix.Translation(root) @ Matrix.Scale(
                job["settings"]["pennantScale"], 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = scale @ obj.matrix_world
            bpy.context.view_layer.update()
            placed_root, _ = registration._flag_root_tip()
            if (placed_root - root).length > 0.05:
                raise RuntimeError(f"Scaled pennant detached: {clip}, {mode}, phase {phase}")
            file = f"{clip}-{mode}-d{direction:02d}-p{phase:02d}.png"
            path = out / file
            base.render_png(path)
            flag_min = min(point.z for point in motion.mesh_vertices(flag))
            grip = Vector(adjustment["gripBefore"])
            tip = Vector(adjustment["tipAfter"])
            horizontal = Vector((tip.x - grip.x, tip.y - grip.y, 0))
            forward_dot = -horizontal.y / horizontal.length if horizontal.length > 1e-5 else 0.0
            rows.append({"clip": clip, "mode": mode, "phase": phase,
                         "fraction": [fraction.numerator, fraction.denominator],
                         "donorDurationSeconds": action["durationSeconds"],
                         "sourceFrames": {
                             kind: (start + float((2 * fraction) % 1 if kind == "rider" and clip == "lc_idle_1"
                                                  else Fraction(11, int(end - 1)) if kind == "horse" and freeze_horse
                                                  else fraction) * (end - start))
                             for kind, (start, end) in ((name, entry["range"])
                                                       for name, entry in timelines.items())},
                         "lanceCorrectionDegrees": adjustment["rotationDegrees"],
                         "lanceTipBeforeZ": adjustment["tipBefore"][2],
                         "lanceTipAfterZ": adjustment["tipAfter"][2],
                         "lanceForwardDot": round(forward_dot, 5),
                         "flagMinWorldZ": round(flag_min, 5),
                         "pennantRootError": round((placed_root - root).length, 5),
                         "image": file, "sha256": target.sha256(path)})
            print(f"HOBILAR_ATTACK_PROOF={clip} {mode} p{phase:02d}", flush=True)
    return rows


def compose_contact_sheet(out: Path, rows: list[dict], phases: tuple[int, ...]) -> Path:
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except ImportError as error:
        raise RuntimeError("Pillow for Python 3.13 is required to compose the proof") from error
    images = [Image.open(out / row["image"]).convert("RGBA") for row in rows]
    boxes = [image.getchannel("A").getbbox() for image in images]
    if any(box is None for box in boxes):
        raise RuntimeError("Blank candidate pose in attack comparison")
    left = max(0, min(box[0] for box in boxes) - 12)
    top = max(0, min(box[1] for box in boxes) - 12)
    right = min(512, max(box[2] for box in boxes) + 12)
    bottom = min(512, max(box[3] for box in boxes) + 12)
    crop = (left, top, right, bottom)
    cell_w, cell_h = right - left + 12, bottom - top + 42
    labels = list(dict.fromkeys((row["clip"], row["mode"]) for row in rows))
    sheet = Image.new("RGB", (180 + cell_w * len(phases), 28 + cell_h * len(labels)), (47, 49, 52))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    lookup = {(row["clip"], row["mode"], row["phase"]): (row, image)
              for row, image in zip(rows, images)}
    for y, (clip, mode) in enumerate(labels):
        draw.text((8, 28 + y * cell_h + 8), clip.replace("lc_", "")[:23], fill="white", font=font)
        draw.text((8, 28 + y * cell_h + 24), mode, fill="white", font=font)
        for x, phase in enumerate(phases):
            row, image = lookup[clip, mode, phase]
            left_x, top_y = 180 + x * cell_w, 28 + y * cell_h
            tile = Image.new("RGBA", (right - left, bottom - top), (72, 74, 77, 255))
            tile.alpha_composite(image.crop(crop))
            sheet.paste(tile.convert("RGB"), (left_x, top_y + 38))
            draw.text((left_x + 3, top_y + 2), f"p{phase:02d}  {row['donorDurationSeconds']:.2f}s",
                      fill="white", font=font)
            draw.text((left_x + 3, top_y + 17),
                      f"pitch {row['lanceCorrectionDegrees']:+.1f}  tipZ {row['lanceTipAfterZ']:.0f}",
                      fill=(245, 190, 170) if abs(row["lanceCorrectionDegrees"]) > 15 else (205, 235, 205),
                      font=font)
    for x, phase in enumerate(phases):
        draw.text((180 + x * cell_w + 3, 5), f"Native attack phase {phase}/17", fill="white", font=font)
    path = out / "attack-idle-comparison.png"
    sheet.save(path)
    return path


def main() -> None:
    opt = arguments()
    if opt.out.exists():
        raise FileExistsError(f"Refusing to overwrite comparison output: {opt.out}")
    if not 0 <= opt.direction < 8 or not 8 <= opt.samples <= 64:
        raise ValueError("Direction must be 0..7 and Cycles samples 8..64")
    phases = tuple(int(value.strip()) for value in opt.phase_indices.split(","))
    if not phases or len(phases) != len(set(phases)) or any(not 0 <= value <= 17 for value in phases):
        raise ValueError("Phase indices must be unique values 0..17")
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing offline Hobilar comparison")
    job, plan, batch, actions = load_frozen_sources(opt.job.resolve())
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    out = opt.out.resolve()
    out.mkdir(parents=True)
    rows = []
    for clip in CLIPS:
        rows.extend(render_clip(job, plan, actions[clip], clip, phases,
                                opt.direction, opt.samples, out))
    sheet = compose_contact_sheet(out, rows, phases)
    manifest = {"schema": "hobilar-attack-comparison-v1",
                "status": "offline diagnostic only; no atlas/install/game change",
                "frozenJob": str(opt.job.resolve()), "frozenJobSha256": FROZEN_JOB_SHA256,
                "planSha256": target.sha256(Path(job["plan"])),
                "batchPlanSha256": target.sha256(Path(plan["sourcePaths"]["donorBatchPlan"])),
                "direction": opt.direction, "phaseIndices": phases, "cyclesSamples": opt.samples,
                "cameraElevationDegrees": plan["camera"]["cameraElevationDegrees"],
                "clips": list(CLIPS), "contactSheet": sheet.name,
                "contactSheetSha256": target.sha256(sheet), "rows": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_ATTACK_COMPARISON=" + str(sheet), flush=True)


if __name__ == "__main__":
    main()
