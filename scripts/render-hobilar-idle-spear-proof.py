"""Offline, bounded Hobilar idle-lance proof against the installed v2 raw frames.

Six exact target poses are the maximum: directions 6/7 at phases 0, 1/2,
and 11/12. Only the rigid spear is pitched about its actual grip; rider,
horse, shield, camera, light and world scale remain byte-for-byte sourced
from the frozen v2 job. No atlas or game files are written.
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
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_idle_target_helpers", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
base, proof, sample, motion, art = target.base, target.proof, target.sample, target.motion, target.art
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


FROZEN_JOB_SHA256 = "59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8"
JOB = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json"
PHASES = (Fraction(0), Fraction(1, 2), Fraction(11, 12))
DIRECTIONS = (6, 7)
TIP_LOCAL = Vector((0, 0, 286.79254))


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--angle", type=float, default=62.0,
                        help="Lance elevation above horizontal, 55..70 degrees")
    parser.add_argument("--samples", type=int, default=16)
    return parser.parse_args(argv)


def pitch_spear(lance: list[bpy.types.Object], angle_degrees: float) -> dict:
    """Rotate only the rigid prop about its grip, preserving its original azimuth."""
    meshes = [obj for obj in lance if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Expected a single SH2 lance mesh")
    mesh = meshes[0]
    grip = mesh.matrix_world @ Vector((0, 0, 0))
    tip = mesh.matrix_world @ TIP_LOCAL
    axis = tip - grip
    heading = Vector((axis.x, axis.y, 0))
    if heading.length < 1e-5:
        raise RuntimeError("Cannot preserve the azimuth of a vertical donor spear")
    heading.normalize()
    radians = math.radians(angle_degrees)
    desired = axis.length * (heading * math.cos(radians) + Vector((0, 0, math.sin(radians))))
    rotation = axis.rotation_difference(desired)
    delta = Matrix.Translation(grip) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-grip)
    for obj in meshes:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    after_grip, after_tip = mesh.matrix_world @ Vector((0, 0, 0)), mesh.matrix_world @ TIP_LOCAL
    after_axis = after_tip - after_grip
    final_angle = math.degrees(math.atan2(after_axis.z, math.hypot(after_axis.x, after_axis.y)))
    hand_error = (after_grip - grip).length
    if hand_error > 0.05 or abs(final_angle - angle_degrees) > 0.05 or after_tip.z < 0:
        raise RuntimeError(f"Upright spear moved its grip or missed its angle: {hand_error}, {final_angle}")
    return {"angleBeforeDegrees": round(math.degrees(math.atan2(axis.z, math.hypot(axis.x, axis.y))), 5),
            "angleAfterDegrees": round(final_angle, 5),
            "rotationDegrees": round(math.degrees(rotation.angle), 5),
            "grip": [round(v, 5) for v in grip],
            "tipBefore": [round(v, 5) for v in tip],
            "tipAfter": [round(v, 5) for v in after_tip],
            "handError": round(hand_error, 5)}


def verify_sources() -> tuple[dict, dict, dict]:
    if target.sha256(JOB).lower() != FROZEN_JOB_SHA256.lower():
        raise ValueError("Frozen v2 job changed")
    job = json.loads(JOB.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job.get("targetSlots") != 2080:
        raise ValueError("Unexpected v2 job")
    for name, digest in job["codeHashes"].items():
        if target.sha256(ROOT / name).lower() != digest.lower():
            raise ValueError(f"Frozen renderer changed: {name}")
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])).lower() != entry["sha256"].lower():
            raise ValueError(f"Frozen source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    if len(plan["records"]) != 2080 or plan.get("schema") != "hobilar-knight-target-plan-v1":
        raise ValueError("Unexpected exact Knight target plan")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(row for row in batch["actions"] if row["name"] == "lc_idle_1")
    return job, plan, action


def compose_sheet(out: Path, rows: list[dict]) -> tuple[Path, list[dict]]:
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    images = []
    for row in rows:
        installed = Image.open(Path(row["installedColor"])).convert("RGBA")
        changed = Image.open(out / row["candidateColor"]).convert("RGBA")
        mask = Image.open(out / row["candidateMask"]).convert("RGBA")
        ibox, cbox, mbox = (image.getchannel("A").getbbox() for image in (installed, changed, mask))
        if not ibox or not cbox or not mbox:
            raise RuntimeError(f"Blank installed/candidate/mask image: {row['renderKey']}")
        mask_pixels = sum(1 for value in mask.getchannel("R").getdata() if value >= 100)
        if mask_pixels < 100:
            raise RuntimeError(f"Missing Hobilar team-mask pixels: {row['renderKey']}")
        row["candidateMaskRedPixels"] = mask_pixels
        row["installedAlphaBox"] = list(ibox)
        row["candidateAlphaBox"] = list(cbox)
        images.append((installed, changed))
    all_boxes = [box for row in rows for box in (row["installedAlphaBox"], row["candidateAlphaBox"])]
    crop = (max(0, min(box[0] for box in all_boxes) - 8),
            max(0, min(box[1] for box in all_boxes) - 8),
            min(512, max(box[2] for box in all_boxes) + 8),
            min(512, max(box[3] for box in all_boxes) + 8))
    cell_w, cell_h = crop[2] - crop[0], crop[3] - crop[1]
    pad_x, pad_y = 28, 32
    sheet = Image.new("RGB", (pad_x + 3 * cell_w, pad_y + 4 * (cell_h + 22)), (50, 52, 55))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (row, pair) in enumerate(zip(rows, images)):
        direction_index = DIRECTIONS.index(row["direction"])
        phase_index = PHASES.index(Fraction(*row["phase"]))
        for variant_index, image in enumerate(pair):
            x = pad_x + phase_index * cell_w
            y = pad_y + (direction_index * 2 + variant_index) * (cell_h + 22)
            tile = Image.new("RGBA", (cell_w, cell_h), (75, 77, 80, 255))
            tile.alpha_composite(image.crop(crop))
            sheet.paste(tile.convert("RGB"), (x, y + 22))
            label = "installed" if variant_index == 0 else f"upright {row['angleAfterDegrees']:.0f}°"
            draw.text((x + 4, y + 3), f"d{row['direction']:02d}  {label}", fill="white", font=font)
    for index, phase in enumerate(PHASES):
        draw.text((pad_x + index * cell_w + 4, 6), f"exact idle phase {phase}", fill="white", font=font)
    path = out / "idle-spear-side-by-side.png"
    sheet.save(path)
    return path, rows


def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or not out.name.startswith("idle-spear-proof-"):
        raise ValueError("Use a fresh output/sh2-hobilar/idle-spear-proof-* directory")
    if out.exists():
        raise FileExistsError(out)
    if not 55 <= opt.angle <= 70 or not 8 <= opt.samples <= 32:
        raise ValueError("Angle must be 55..70 degrees and Cycles samples 8..32")
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing offline idle-spear render")
    job, plan, action = verify_sources()
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(opt.samples)
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files, geometry = plan["donorFiles"]["lc_idle_1"], plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    timelines = {"rider": sample.assign_action(rig, repeats=2),
                 "horse": sample.assign_action(motion.rig_of(horse, "horse"),
                                                freeze="freeze" in action["horseTiming"]),
                 "flag": sample.assign_action(motion.rig_of(flag, "flag"))}
    art.taper_boots(next(obj for obj in rider if obj.type == "MESH"), job["settings"]["bootScale"])
    for group in (rider, horse):
        for obj in group:
            if obj.type == "MESH":
                art.smooth_mesh(obj, job["settings"]["smoothFactor"])
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    lance_bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
    registration = FlagRegistration(
        flag, lance, anchor_local=Vector(job["settings"]["flagAnchorLanceLocal"]))
    texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
    cross = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_neutral_materials(groups, texture, cross)
    target.apply_shield_material_policy(groups, job, "beauty")
    art.set_white_flag(flag)
    beauty = base.snapshot_materials(groups)
    proof.set_mask_materials(groups, cross)
    target.apply_shield_material_policy(groups, job, "mask")
    art.select_flag_cross(flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
    masks = base.snapshot_materials(groups)
    scene = bpy.context.scene
    out.mkdir(parents=True)
    rows = []
    for direction in DIRECTIONS:
        orbit = Matrix.Rotation(math.radians(plan["camera"]["turntableDegrees"][direction]), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ bases[obj.name]
        bpy.context.view_layer.update()
        for fraction in PHASES:
            if base.game_running():
                raise RuntimeError("SHCDE started; stopping offline idle-spear render")
            record = next((entry for entry in plan["records"]
                           if entry["donorClip"] == "lc_idle_1" and
                           entry["donorDirection"] == direction and
                           target.exact_fraction(entry) == fraction and
                           "x" not in entry["sprite"]), None)
            if record is None:
                raise RuntimeError(f"No exact native idle record for d{direction} at {fraction}")
            for obj in lance:
                if obj.type == "MESH":
                    obj.matrix_basis = lance_bases[obj.name].copy()
            timeline = Fraction(1) + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            scene.frame_set(whole, subframe=float(timeline - whole))
            pitch = pitch_spear(lance, opt.angle)
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Detached pennant: d{direction} {fraction}")
            hang = art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"])
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = scale @ obj.matrix_world
            bpy.context.view_layer.update()
            placed_root, _ = registration._flag_root_tip()
            root_error = (placed_root - root).length
            if root_error > 0.05:
                raise RuntimeError(f"Scaled pennant detached: d{direction} {fraction}")
            pivot = world_to_camera_view(scene, camera, Vector(record["groundAnchorWorld"]))
            expected = record["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Ground pivot shifted: d{direction} {fraction}")
            visible = [obj for group in groups.values() for obj in group]
            projected = [world_to_camera_view(scene, camera, point)
                         for point in motion.mesh_vertices(visible)]
            limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                      [max(p.x for p in projected), max(p.y for p in projected)]]
            if any(value <= 0 or value >= 1 for pair in limits for value in pair):
                raise RuntimeError(f"Canvas clipping: d{direction} {fraction}: {limits}")
            flag_min_z = min(point.z for point in motion.mesh_vertices(flag))
            if flag_min_z < -0.05:
                raise RuntimeError(f"Pennant clips ground: d{direction} {fraction}: {flag_min_z}")
            key = record["renderKey"]
            raw = JOB.parent / "raw"
            meta = json.loads((raw / "meta" / f"{key}.json").read_text(encoding="utf-8"))
            original_shadow = json.loads((raw / "shadow" / f"{key}.json").read_text(encoding="utf-8"))
            shadow = base.projected_shadow_triangles(groups, camera, plan["camera"]["canvasPixels"], direction)
            if shadow != original_shadow["triangles"]:
                raise RuntimeError(f"Unchanged rider/horse/shield shadow differs: {key}")
            color, mask = out / f"{key}-upright.png", out / f"{key}-upright-mask.png"
            base.restore_materials(groups, beauty)
            scene.view_settings.view_transform, scene.view_settings.look = "Standard", job["settings"]["look"]
            base.render_png(color)
            base.restore_materials(groups, masks)
            scene.view_settings.view_transform, scene.view_settings.look = "Raw", "None"
            base.render_png(mask)
            rows.append({"renderKey": key, "nativeSprite": record["sprite"],
                         "direction": direction, "phase": [fraction.numerator, fraction.denominator],
                         "installedColor": str(raw / meta["outputs"]["color"]["file"]),
                         "installedColorSha256": meta["outputs"]["color"]["sha256"],
                         "candidateColor": color.name, "candidateColorSha256": target.sha256(color),
                         "candidateMask": mask.name, "candidateMaskSha256": target.sha256(mask),
                         "angleAfterDegrees": pitch["angleAfterDegrees"],
                         "spear": pitch, "pennantRootError": root_error,
                         "flagMinWorldZ": flag_min_z, "projectedBounds": limits,
                         "pivot": [pivot.x, pivot.y],
                         "shadowTrianglesUnchanged": len(shadow),
                         "flagHang": hang})
            print(f"HOBILAR_IDLE_SPEAR_PROOF={key}", flush=True)
    sheet, rows = compose_sheet(out, rows)
    manifest = {"schema": "hobilar-idle-spear-proof-v1",
                "status": "offline candidate only; no world atlas, runtime or game change",
                "frozenJob": str(JOB), "frozenJobSha256": FROZEN_JOB_SHA256,
                "angleDegrees": opt.angle, "samples": opt.samples,
                "cameraElevationDegrees": plan["camera"]["cameraElevationDegrees"],
                "pixelsPerUnit": job["settings"]["pixelsPerUnit"],
                "directions": list(DIRECTIONS),
                "phases": [[p.numerator, p.denominator] for p in PHASES],
                "contactSheet": sheet.name, "contactSheetSha256": target.sha256(sheet),
                "rows": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_IDLE_SPEAR_SHEET=" + str(sheet), flush=True)


if __name__ == "__main__":
    main()
