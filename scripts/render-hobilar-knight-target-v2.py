"""Render v2 Hobilar art at exact-rational native Knight target phases.

Each unique renderKey is evaluated once from SH2 rider/horse/flag rigs at the
target's rational phase. Native sprite aliases are produced separately. The
passed 16-fps semantic PNGs are never used as source images.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("hobilar_semantic_render_helpers",
                                              ROOT / "scripts/render-hobilar-production.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
proof, sample, motion = base.proof, base.sample, base.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402
art_spec = importlib.util.spec_from_file_location(
    "hobilar_v2_production_art", ROOT / "scripts/render-hobilar-v2-art-proof.py")
art = importlib.util.module_from_spec(art_spec)
art_spec.loader.exec_module(art)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_atomic(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--keys", default="", help="Smoke renderKey list; full jobs omit it")
    return parser.parse_args(argv)


def exact_fraction(record: dict) -> Fraction:
    phase = record["targetPhaseFraction"]
    numerator, denominator = phase["numerator"], phase["denominator"]
    if not isinstance(numerator, int) or not isinstance(denominator, int) or denominator <= 0:
        raise ValueError(f"Malformed rational target phase: {record['sprite']}")
    fraction = Fraction(numerator, denominator)
    if not 0 <= fraction <= 1 or abs(float(fraction) - record["donorFraction"]) > 1e-9:
        raise ValueError(f"Target phase differs from recorded donor fraction: {record['sprite']}")
    return fraction


def assert_source_frames(record: dict, timelines: dict, fraction: Fraction, freeze_horse: bool) -> None:
    for kind in ("rider", "horse", "flag"):
        start, end = timelines[kind]["range"]
        if kind == "rider" and record["donorClip"] == "lc_idle_1":
            source_fraction = (2 * fraction) % 1
        elif kind == "horse" and freeze_horse:
            source_fraction = Fraction(11, int(end - 1))
        else:
            source_fraction = fraction
        expected = start + float(source_fraction) * (end - start)
        if abs(expected - record["sourceFrames"][kind]) > 1e-4:
            raise RuntimeError(f"{record['sprite']}: {kind} source frame disagrees with exact target phase")


def apply_shield_material_policy(groups: dict, job: dict, pass_name: str) -> None:
    """Apply the audited shield-face diffuse and UV team selection in one place.

    The shield's 62 faces share one material slot. The UV mask selects only its
    painted circular face while leaving metallic rim/boss and specular alpha.
    """
    policy = job["settings"]["shieldMaterialPolicy"]
    if policy != "face-neutral-uvmask-v1":
        raise NotImplementedError(f"No audited {pass_name} shield material policy: {policy}")
    if pass_name == "beauty":
        proof.preview.assign_basic_texture(
            groups["shield"], Path(job["sourceHashes"]["shieldNeutralDiffuse"]["path"]),
            "HobilarShieldNeutralFace")
    elif pass_name == "mask":
        mask_image = bpy.data.images.load(
            job["sourceHashes"]["shieldFaceUvMask"]["path"], check_existing=True)
        mask_image.alpha_mode = "CHANNEL_PACKED"
        mask_image.colorspace_settings.name = "Non-Color"
        material = proof.preview.emission_mask_material("HobilarShieldFaceTeamMask", mask_image)
        for obj in groups["shield"]:
            if obj.type == "MESH":
                obj.data.materials.clear()
                obj.data.materials.append(material)
                for polygon in obj.data.polygons:
                    polygon.material_index = 0
    else:
        raise ValueError(f"Unknown shield render pass {pass_name}")


def complete_raw(path: Path, raw: Path, key: str, job_sha: str) -> bool:
    if not path.is_file():
        return False
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
        return (meta.get("schema") == "hobilar-knight-target-raw-v1" and
                meta.get("renderKey") == key and meta.get("jobSha256") == job_sha and
                all((raw / item["file"]).is_file() and
                    sha256(raw / item["file"]) == item["sha256"]
                    for item in meta["outputs"].values()))
    except (ValueError, KeyError, OSError):
        return False


def camera_settings(plan: dict) -> dict:
    camera = dict(plan["camera"])
    if camera["cameraType"] != "orthographic" or camera["cameraElevationDegrees"] != 30:
        raise ValueError("Target plan camera recipe differs from the validated 30-degree art")
    # The target plan intentionally omits cameraTargetWorld but records its
    # projected ground pivot. Recover the only Z-axis target consistent with it.
    target_z = ((0.5 - camera["groundPivotBottomOriginNormalized"][1]) *
                camera["orthoScale"] / math.cos(math.radians(30)))
    if abs(target_z - 240) > 1e-5:
        raise ValueError(f"Unexpected derived camera target Z: {target_z}")
    camera["cameraTargetWorld"] = [0, 0, target_z]
    return {"settings": camera}


def main() -> None:
    opt = args()
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing target-slot render")
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job.get("mode") != "full" or \
       job.get("artVariant") != "hobilar-v2-white-cross-tip-banner":
        raise ValueError("Missing target-slot render job")
    for name, digest in job["codeHashes"].items():
        if sha256(ROOT / name) != digest:
            raise ValueError(f"Pipeline code changed after job creation: {name}")
    for name, entry in job["sourceHashes"].items():
        if sha256(Path(entry["path"])) != entry["sha256"]:
            raise ValueError(f"Source changed after job creation: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080 or \
       plan.get("uniqueDirectRenderCount") != 944:
        raise ValueError("Expected exact 2,080-slot / 944-render Knight target plan")
    aliases: dict[str, list[dict]] = {}
    for record in plan["records"]:
        aliases.setdefault(record["renderKey"], []).append(record)
    requested = {key.strip() for key in opt.keys.split(",") if key.strip()}
    if not job.get("fullArtQaSha256"):
        raise ValueError("Full v2 target action requires separately audited art/direction QA")
    if requested and (opt.action != "lc_walk" or requested != set(job["smokeRenderKeys"])):
        raise ValueError("Only the two frozen exact walk keys may be used for a bounded raw smoke")
    records = [group[0] for key, group in aliases.items()
               if group[0]["donorClip"] == opt.action and
               (not requested or key in requested)]
    if not records or (requested and len(records) != 2):
        raise ValueError("No valid target records selected")
    if any(record["renderMethod"] != "direct_donor_rig_evaluation" for record in records):
        raise ValueError("A target record requested a nearest semantic PNG")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(item for item in batch["actions"] if item["name"] == opt.action)
    raw = candidate / "raw"
    for sub in ("color", "mask", "shadow", "meta"):
        (raw / sub).mkdir(parents=True, exist_ok=True)
    job_sha = sha256(job_path)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(camera_settings(plan))
    proof.configure_cycles(job["settings"]["cyclesSamples"])
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files = plan["donorFiles"][opt.action]
    geometry = plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    freeze_horse = "freeze" in action["horseTiming"]
    timelines = {
        "rider": sample.assign_action(rig, repeats=2 if opt.action == "lc_idle_1" else 1),
        "horse": sample.assign_action(motion.rig_of(horse, "horse"), freeze=freeze_horse),
        "flag": sample.assign_action(motion.rig_of(flag, "flag")),
    }
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    boot_audit = art.taper_boots(rider_mesh, job["settings"]["bootScale"])
    smoothing = [art.smooth_mesh(obj, job["settings"]["smoothFactor"])
                 for group in (rider, horse) for obj in group if obj.type == "MESH"]
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    lance_bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
    registration = FlagRegistration(flag, lance,
                                    anchor_local=Vector(job["settings"]["flagAnchorLanceLocal"]))
    texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
    uv_mask = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_neutral_materials(groups, texture, uv_mask)
    apply_shield_material_policy(groups, job, "beauty")
    art.set_white_flag(flag)
    beauty_materials = base.snapshot_materials(groups)
    proof.set_mask_materials(groups, uv_mask)
    apply_shield_material_policy(groups, job, "mask")
    art.select_flag_cross(flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
    mask_materials = base.snapshot_materials(groups)
    scene = bpy.context.scene
    size = plan["camera"]["canvasPixels"]
    rendered = skipped = 0
    for record in records:
        key = record["renderKey"]
        meta_path = raw / "meta" / f"{key}.json"
        if complete_raw(meta_path, raw, key, job_sha):
            skipped += 1
            continue
        fraction = exact_fraction(record)
        assert_source_frames(record, timelines, fraction, freeze_horse)
        for obj in lance:
            if obj.type == "MESH":
                obj.matrix_basis = lance_bases[obj.name].copy()
        direction = record["donorDirection"]
        orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ bases[obj.name]
        bpy.context.view_layer.update()
        timeline = Fraction(1, 1) + 100 * fraction
        whole = timeline.numerator // timeline.denominator
        scene.frame_set(whole, subframe=float(timeline - whole))
        minimum_tip_z = (job["settings"]["attackMinimumTipZ"]
                         if opt.action == "lc_stationary_attack" else
                         job["settings"]["deathMinimumTipZ"] if opt.action == "lc_death" else
                         job["settings"]["lanceMinimumTipZ"])
        lance_adjustment = art.lift_lance_about_grip(lance, minimum_tip_z)
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > 0.05:
            raise RuntimeError(f"Detached pennant in {key}: {pennant}")
        gravity_blend = (job["settings"]["deathFlagGravityBlend"]
                         if opt.action == "lc_death" else job["settings"]["flagGravityBlend"])
        hang = art.hang_flag(registration, flag, gravity_blend)
        scale = job["settings"]["pennantScale"]
        if scale != 1.0:
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            transformation = Matrix.Translation(root) @ Matrix.Scale(scale, 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = transformation @ obj.matrix_world
            bpy.context.view_layer.update()
            scaled_root, _ = registration._flag_root_tip()
            if (scaled_root - root).length > 0.05:
                raise RuntimeError(f"Pennant scale detached cloth in {key}")
        pivot = world_to_camera_view(scene, camera, Vector(record["groundAnchorWorld"]))
        expected = record["groundPivotBottomOriginNormalized"]
        if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
            raise RuntimeError(f"Ground pivot shifted in {key}: {pivot.x}, {pivot.y}")
        shield_points = motion.mesh_vertices(shield)
        center = sum(shield_points, Vector()) / len(shield_points)
        shield_local_x = (rig.matrix_world.inverted() @ center).x
        if shield_local_x <= 0:
            raise RuntimeError(f"Shield left the rider's left arm in {key}")
        visible = [obj for objects in groups.values() for obj in objects]
        projected = [world_to_camera_view(scene, camera, point)
                     for point in motion.mesh_vertices(visible)]
        limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                  [max(p.x for p in projected), max(p.y for p in projected)]]
        if any(value <= 0 or value >= 1 for pair in limits for value in pair):
            raise RuntimeError(f"Geometry touches render canvas in {key}: {limits}")
        flag_world_min_z = min(vertex.z for vertex in motion.mesh_vertices(flag))
        if flag_world_min_z < -0.05:
            raise RuntimeError(f"V2 pennant passes below world ground in {key}: {flag_world_min_z}")
        triangles = base.projected_shadow_triangles(groups, camera, size, direction)
        shadow_path = raw / "shadow" / f"{key}.json"
        write_json_atomic(shadow_path, {"groups": ["rider", "horse", "shield"],
                                        "triangles": triangles,
                                        "shadowSlopeWorld": list(orbit @ base.SHADOW_SLOPE)})
        color_path = raw / "color" / f"{key}.png"
        mask_path = raw / "mask" / f"{key}_m.png"
        base.restore_materials(groups, beauty_materials)
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "Medium High Contrast"
        base.render_png(color_path)
        base.restore_materials(groups, mask_materials)
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        base.render_png(mask_path)
        outputs = {
            "color": {"file": str(color_path.relative_to(raw)), "sha256": sha256(color_path)},
            "mask": {"file": str(mask_path.relative_to(raw)), "sha256": sha256(mask_path)},
            "shadow": {"file": str(shadow_path.relative_to(raw)), "sha256": sha256(shadow_path)},
        }
        write_json_atomic(meta_path, {
            "schema": "hobilar-knight-target-raw-v1", "renderKey": key,
            "jobSha256": job_sha, "representativeSprite": record["sprite"],
            "nativeAliases": [item["sprite"] for item in aliases[key]],
            "donorClip": opt.action, "donorDirection": direction,
            "targetPhaseFraction": record["targetPhaseFraction"],
            "donorTimeSeconds": float(fraction) * record["targetDurationSeconds"],
            "sourceFrames": record["sourceFrames"], "timelineFrame": float(timeline),
            "pivotBottomOrigin": [pivot.x, pivot.y], "projectedBounds": limits,
            "pennant": pennant, "pennantScale": scale, "shieldRigLocalX": shield_local_x,
            "artVariant": job["artVariant"], "flagHang": hang,
            "flagWorldMinZ": round(flag_world_min_z, 5),
            "flagGravityBlend": gravity_blend, "lanceAdjustment": lance_adjustment,
            "bootTaper": boot_audit, "smoothing": smoothing,
            "shieldMaterialPolicy": job["settings"]["shieldMaterialPolicy"],
            "shadowGroups": ["rider", "horse", "shield"],
            "shadowTriangleCount": len(triangles), "outputs": outputs,
        })
        rendered += 1
        print(f"HOBILAR_KNIGHT_TARGET_RAW={key}", flush=True)
    print(json.dumps({"action": opt.action, "rendered": rendered, "skipped": skipped,
                      "expectedUniqueKeys": len(records)}, indent=2), flush=True)


if __name__ == "__main__":
    main()
