"""UNIT-05l: upright mounted carry and horse-rear pennant for idle, walk and canter.

Renders one donor action (lc_idle_1, lc_walk or lc_canter) against the frozen v2
Knight target job. Only the rigid spear and the pennant change:

* The spear is set to one fixed carry direction for every phase of every clip:
  62 degrees elevation and the installed idle azimuth, rotated about the rider's
  actual hand grip (yaw first, then pitch, so the shaft does not pick up an
  arbitrary roll). Idle therefore matches 0.8.14; walk and canter stop couching.
* The pennant root edge stays on the installed 0.8.14 wood edge (lance-local
  15->6, "opposite-surface") at shaft Z200. The cloth is rolled about the shaft
  so its free edge points to the HORSE REAR (measured per frame from the horse
  rig, not screen space), then scaled to 0.65 and draped toward gravity with a
  free-cloth bend toward gravity (default 0.3; 0.55 folds a rear-trailing cloth
  onto the backward shaft line of a forward-leaning spear and reads edge-on). Donor per-phase flutter from
  the action's own flag clip is preserved.

Rider, horse, shield, camera, light, pivots, masks and compact shadows come from
the frozen v2 job and are checked against its raw checkpoints. Output goes to a
fresh output/sh2-hobilar/mounted-carry-* directory; nothing is installed.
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
from mathutils.bvhtree import BVHTree  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location(
    "hobilar_carry_idle_helpers", ROOT / "scripts/render-hobilar-idle-spear-proof.py")
idle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(idle)
target, base, proof, sample, motion, art = (idle.target, idle.base, idle.proof, idle.sample,
                                            idle.motion, idle.art)
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


SCHEMA = "hobilar-mounted-carry-raw-v1"
ACTIONS = ("lc_idle_1", "lc_walk", "lc_canter")
CARRY_ELEVATION = 62.0
# Measured from every installed 0.8.14 idle source: grip->tip heading at 62 deg.
CARRY_AZIMUTH = -1.66654
FLAG_SIDE = "opposite-surface"
DEFAULT_CLOTH_DRAPE = 0.3
PROOF_PHASES = {"lc_idle_1": (Fraction(0), Fraction(1, 2), Fraction(11, 12)),
                "lc_walk": (Fraction(0), Fraction(1, 32), Fraction(1, 2), Fraction(31, 32)),
                "lc_canter": (Fraction(0), Fraction(1, 32), Fraction(1, 2), Fraction(31, 32))}
MIN_REAR_PROJECTION = 10.0


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--action", choices=ACTIONS, required=True)
    parser.add_argument("--mode", choices=("proof", "full"), required=True)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--keys", default="", help="Optional explicit renderKey list (proof only)")
    parser.add_argument("--wind-roll-degrees", type=float, default=0.0,
                        help="Extra roll after aiming the free cloth at the horse rear, -30..30")
    parser.add_argument("--cloth-drape", type=float, default=DEFAULT_CLOTH_DRAPE,
                        help="Free-cloth bend toward gravity after the rear roll, 0.2..0.55")
    return parser.parse_args(argv)


def carry_direction() -> Vector:
    el, az = math.radians(CARRY_ELEVATION), math.radians(CARRY_AZIMUTH)
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def set_carry(lance: list[bpy.types.Object]) -> dict:
    """Yaw then pitch the rigid spear about its grip to the fixed carry direction."""
    meshes = [obj for obj in lance if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Expected a single SH2 lance mesh")
    mesh = meshes[0]
    grip = mesh.matrix_world @ Vector((0, 0, 0))
    tip = mesh.matrix_world @ idle.TIP_LOCAL
    axis = tip - grip
    before_el = math.degrees(math.atan2(axis.z, math.hypot(axis.x, axis.y)))
    before_az = math.degrees(math.atan2(axis.x, -axis.y))
    heading = Vector((axis.x, axis.y, 0))
    if heading.length < 1e-5:
        raise RuntimeError("Vertical donor spear has no azimuth")
    desired = carry_direction()
    yaw = Vector((heading.x, heading.y, 0)).normalized().rotation_difference(
        Vector((desired.x, desired.y, 0)).normalized())
    yawed = yaw @ axis
    pitch = yawed.rotation_difference(desired * axis.length)
    rotation = (pitch @ yaw).to_matrix().to_4x4()
    delta = Matrix.Translation(grip) @ rotation @ Matrix.Translation(-grip)
    mesh.matrix_world = delta @ mesh.matrix_world
    bpy.context.view_layer.update()
    after_grip, after_tip = mesh.matrix_world @ Vector((0, 0, 0)), mesh.matrix_world @ idle.TIP_LOCAL
    after = after_tip - after_grip
    el = math.degrees(math.atan2(after.z, math.hypot(after.x, after.y)))
    az = math.degrees(math.atan2(after.x, -after.y))
    hand_error = (after_grip - grip).length
    if hand_error > 0.05 or abs(el - CARRY_ELEVATION) > 0.05 or abs(az - CARRY_AZIMUTH) > 0.05:
        raise RuntimeError(f"Carry spear missed grip/angle: {hand_error}, {el}, {az}")
    return {"angleBeforeDegrees": round(before_el, 5), "azimuthBeforeDegrees": round(before_az, 5),
            "angleAfterDegrees": round(el, 5), "azimuthAfterDegrees": round(az, 5),
            "rotationDegrees": round(math.degrees((pitch @ yaw).angle), 5),
            "grip": [round(v, 5) for v in grip], "tipBefore": [round(v, 5) for v in tip],
            "tipAfter": [round(v, 5) for v in after_tip], "handError": round(hand_error, 6)}


def horse_forward(horse_rig: bpy.types.Object) -> tuple[Vector, dict]:
    """Horse-local front from its own head and pelvis bones at this phase."""
    bones = horse_rig.pose.bones
    names = [bone.name for bone in bones]
    heads = [name for name in names if "head" in name.lower()]
    rears = [name for name in names if "pelvis" in name.lower()] or \
            [name for name in names if "tail" in name.lower()]
    if not heads or not rears:
        raise RuntimeError(f"Horse rig head/pelvis bones not found: {names}")
    head = sum((horse_rig.matrix_world @ bones[name].head for name in heads), Vector()) / len(heads)
    rear = sum((horse_rig.matrix_world @ bones[name].head for name in rears), Vector()) / len(rears)
    forward = Vector((head.x - rear.x, head.y - rear.y, 0))
    if forward.length < 20:
        raise RuntimeError("Horse head/pelvis too close to define a front")
    forward.normalize()
    if forward.dot(Vector((0, -1, 0))) < 0.9:
        raise RuntimeError(f"Frozen donor horse no longer faces model -Y: {list(forward)}")
    return forward, {"headBones": heads, "rearBones": rears,
                     "forwardWorld": [round(v, 5) for v in forward]}


def roll_flag_rear(registration: FlagRegistration, flag: list[bpy.types.Object],
                   rear: Vector, extra_degrees: float) -> dict:
    """Roll the attached cloth about the shaft so its free edge aims at the horse rear."""
    root, tip = registration._flag_root_tip()
    _, _, axis = idle.shaft_surface_strip(registration, FLAG_SIDE)
    trailing = tip - root
    radial = trailing - axis * trailing.dot(axis)
    rear_radial = rear - axis * rear.dot(axis)
    if radial.length < 1e-5 or rear_radial.length < 1e-5:
        raise RuntimeError("Cannot determine rearward roll about the carry spear")
    radial.normalize()
    rear_radial.normalize()
    angle = math.atan2(axis.dot(radial.cross(rear_radial)), radial.dot(rear_radial))
    angle += math.radians(extra_degrees)
    delta = Matrix.Translation(root) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-root)
    for obj in flag:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    contact = idle.edge_contact_after_scale(registration, require_wood_span=False, side=FLAG_SIDE)
    return {"rollDegrees": math.degrees(angle), "extraDegrees": extra_degrees,
            "rearRadialWorld": list(rear_radial), "endpointErrors": contact["endpointErrors"]}


def rear_metric(baked: bpy.types.Object, rear: Vector, rider_bvh: BVHTree,
                registration: FlagRegistration) -> dict:
    points = [baked.matrix_world @ vertex.co for vertex in baked.data.vertices]
    root = (points[0] + points[4]) / 2
    tip = (points[1] + points[3]) / 2
    free = tip - root
    projections = [(point - root).dot(rear) for point in points]
    free_edge = min((points[i] - root).dot(rear) for i in (1, 3))
    if free.dot(rear) < MIN_REAR_PROJECTION or free_edge <= 0:
        raise RuntimeError(f"Pennant free edge does not trail to the horse rear: {free.dot(rear)}, {free_edge}")
    rider_gap = min(rider_bvh.find_nearest(point)[3] for point in points)
    # Wood-face relation (informational): the 0.8.14 6-o'clock face normal.
    current = registration.lance_mesh.matrix_world @ idle.shaft_edge_anchor([registration.lance_mesh], FLAG_SIDE)
    other = registration.lance_mesh.matrix_world @ idle.shaft_edge_anchor([registration.lance_mesh], "baseline")
    outward = (current - (current + other) / 2).normalized()
    return {"root": list(root), "freeTip": list(tip), "freeVector": list(free),
            "rearProjection": free.dot(rear), "rearProjectionNormalized": free.dot(rear) / free.length,
            "freeEdgeMinRearProjection": free_edge,
            "vertexRearProjectionRange": [min(projections), max(projections)],
            "tieFaceOutwardWorld": list(outward),
            "tieFaceOutwardDotFree": free.normalized().dot(outward),
            "minClothToRiderDistance": rider_gap}


def evaluated_bvh(objects: list[bpy.types.Object]) -> BVHTree:
    deps = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for obj in objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        offset = len(verts)
        verts.extend(evaluated.matrix_world @ v.co for v in mesh.vertices)
        polys.extend([offset + i for i in p.vertices] for p in mesh.polygons)
        evaluated.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def pixel(scene, camera, point: Vector, size: int) -> list[float]:
    p = world_to_camera_view(scene, camera, Vector(point))
    return [p.x * size, (1 - p.y) * size]


def verify_sources(action_name: str) -> tuple[dict, dict, dict]:
    if target.sha256(idle.JOB).lower() != idle.FROZEN_JOB_SHA256.lower():
        raise ValueError("Frozen v2 job changed")
    job = json.loads(idle.JOB.read_text(encoding="utf-8"))
    for name, digest in job["codeHashes"].items():
        if target.sha256(ROOT / name).lower() != digest.lower():
            raise ValueError(f"Frozen renderer changed: {name}")
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])).lower() != entry["sha256"].lower():
            raise ValueError(f"Frozen source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    if len(plan["records"]) != 2080:
        raise ValueError("Unexpected exact Knight target plan")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(row for row in batch["actions"] if row["name"] == action_name)
    return job, plan, action


def complete(meta_path: Path, raw: Path, key: str) -> bool:
    if not meta_path.is_file():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return meta.get("schema") == SCHEMA and meta.get("key") == key and all(
            (raw / item["file"]).is_file() and target.sha256(raw / item["file"]) == item["sha256"]
            for item in meta["outputs"].values())
    except (ValueError, KeyError, OSError):
        return False


def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or not out.name.startswith("mounted-carry-"):
        raise ValueError("Use an output/sh2-hobilar/mounted-carry-* directory")
    if opt.mode == "full" and opt.samples != 64:
        raise ValueError("Full carry bake is pinned to the frozen 64 Cycles samples")
    if not 8 <= opt.samples <= 64 or not -30 <= opt.wind_roll_degrees <= 30 or \
            not 0.2 <= opt.cloth_drape <= 0.55:
        raise ValueError("Samples 8..64, wind roll -30..30")
    manifest_path = out / f"manifest-{opt.action}.json"
    if manifest_path.exists():
        raise FileExistsError(manifest_path)
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing offline carry render")
    job, plan, action = verify_sources(opt.action)
    groups_by_key: dict[str, list[dict]] = {}
    for record in plan["records"]:
        if record["donorClip"] == opt.action:
            groups_by_key.setdefault(record["renderKey"], []).append(record)
    expected = 96 if opt.action == "lc_idle_1" else 256
    if len(groups_by_key) != expected:
        raise RuntimeError(f"{opt.action}: expected {expected} unique keys, got {len(groups_by_key)}")
    requested = {key.strip() for key in opt.keys.split(",") if key.strip()}
    if requested and opt.mode == "full":
        raise ValueError("--keys is for proof mode only")
    selected = []
    for key, group in sorted(groups_by_key.items()):
        record = group[0]
        fraction = target.exact_fraction(record)
        if opt.mode == "full" or (key in requested if requested else
                                  fraction in PROOF_PHASES[opt.action]):
            selected.append((key, record, fraction))
    if opt.mode == "proof" and not requested and \
            len(selected) != 8 * len(PROOF_PHASES[opt.action]):
        raise RuntimeError(f"Proof phases not all present in 8 facings: {len(selected)}")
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
    files, geometry = plan["donorFiles"][opt.action], plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    horse_rig = motion.rig_of(horse, "horse")
    freeze_horse = "freeze" in action["horseTiming"]
    timelines = {"rider": sample.assign_action(rig, repeats=2 if opt.action == "lc_idle_1" else 1),
                 "horse": sample.assign_action(horse_rig, freeze=freeze_horse),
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
    registration = FlagRegistration(flag, lance,
                                    anchor_local=idle.shaft_edge_anchor(lance, FLAG_SIDE))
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
    size = plan["camera"]["canvasPixels"]
    raw = out / "raw"
    for child in ("color", "mask", "shadow", "meta"):
        (raw / child).mkdir(parents=True, exist_ok=True)
    frozen_raw = idle.JOB.parent / "raw"
    rows, skipped = [], 0
    for key, record, fraction in selected:
        meta_path = raw / "meta" / f"{key}.json"
        if complete(meta_path, raw, key):
            rows.append(json.loads(meta_path.read_text(encoding="utf-8")))
            skipped += 1
            continue
        if base.game_running():
            raise RuntimeError("SHCDE started; stopping offline carry render")
        target.assert_source_frames(record, timelines, fraction, freeze_horse)
        direction = record["donorDirection"]
        orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ bases[obj.name]
        for obj in lance:
            if obj.type == "MESH":
                obj.matrix_basis = lance_bases[obj.name].copy()
        bpy.context.view_layer.update()
        timeline = Fraction(1) + 100 * fraction
        whole = timeline.numerator // timeline.denominator
        scene.frame_set(whole, subframe=float(timeline - whole))
        forward, horse_axes = horse_forward(horse_rig)
        rear = -forward
        spear = set_carry(lance)
        if spear["tipAfter"][2] < job["settings"]["lanceMinimumTipZ"]:
            raise RuntimeError(f"Carry spear tip below clearance: {key}")
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > 0.05:
            raise RuntimeError(f"Detached pennant: {key}")
        edge_alignment = idle.align_flag_edge(registration, flag, FLAG_SIDE)
        wind = roll_flag_rear(registration, flag, rear, opt.wind_roll_degrees)
        root = registration.lance_mesh.matrix_world @ registration.anchor_local
        scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ \
            Matrix.Translation(-root)
        for obj in flag:
            obj.matrix_world = scale @ obj.matrix_world
        bpy.context.view_layer.update()
        placed_root, _ = registration._flag_root_tip()
        root_error = (placed_root - root).length
        if root_error > 0.05:
            raise RuntimeError(f"Scaled pennant detached: {key}")
        edge_contact = idle.edge_contact_after_scale(registration, side=FLAG_SIDE)
        baked_flag, drape = idle.bake_draped_flag(registration, opt.cloth_drape, FLAG_SIDE)
        rider_bvh = evaluated_bvh(rider)
        rearward = rear_metric(baked_flag, rear, rider_bvh, registration)
        pivot = world_to_camera_view(scene, camera, Vector(record["groundAnchorWorld"]))
        expected_pivot = record["groundPivotBottomOriginNormalized"]
        if abs(pivot.x - expected_pivot[0]) > 1e-5 or abs(pivot.y - expected_pivot[1]) > 1e-5:
            raise RuntimeError(f"Ground pivot shifted: {key}")
        visible = [obj for name, group in groups.items() if name != "flag" for obj in group] + [baked_flag]
        projected = [world_to_camera_view(scene, camera, point) for point in motion.mesh_vertices(visible)]
        limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                  [max(p.x for p in projected), max(p.y for p in projected)]]
        if any(value <= 0 or value >= 1 for pair in limits for value in pair):
            raise RuntimeError(f"Canvas clipping: {key}: {limits}")
        flag_min_z = min(point.z for point in motion.mesh_vertices([baked_flag]))
        if flag_min_z < -0.05:
            raise RuntimeError(f"Pennant clips ground: {key}")
        shadow = base.projected_shadow_triangles(groups, camera, size, direction)
        frozen_meta = json.loads((frozen_raw / "meta" / f"{key}.json").read_text(encoding="utf-8"))
        frozen_shadow = json.loads((frozen_raw / "shadow" / f"{key}.json").read_text(encoding="utf-8"))
        if shadow != frozen_shadow["triangles"]:
            raise RuntimeError(f"Rider/horse/shield shadow differs from frozen v2: {key}")
        shadow_path = raw / "shadow" / f"{key}.json"
        shadow_path.write_bytes((frozen_raw / "shadow" / f"{key}.json").read_bytes())
        color, mask = raw / "color" / f"{key}.png", raw / "mask" / f"{key}_m.png"
        base.restore_materials(groups, beauty)
        baked_flag.data.materials.clear()
        baked_flag.data.materials.append(beauty[registration.flag_mesh.name][0][0])
        for polygon in baked_flag.data.polygons:
            polygon.material_index = 0
        scene.view_settings.view_transform, scene.view_settings.look = "Standard", job["settings"]["look"]
        base.render_png(color)
        base.restore_materials(groups, masks)
        baked_flag.data.materials.clear()
        baked_flag.data.materials.append(masks[registration.flag_mesh.name][0][0])
        scene.view_settings.view_transform, scene.view_settings.look = "Raw", "None"
        base.render_png(mask)
        pixels = {"grip": pixel(scene, camera, Vector(spear["grip"]), size),
                  "tip": pixel(scene, camera, Vector(spear["tipAfter"]), size),
                  "clothRoot": pixel(scene, camera, Vector(rearward["root"]), size),
                  "clothTip": pixel(scene, camera, Vector(rearward["freeTip"]), size),
                  "pivot": [pivot.x * size, (1 - pivot.y) * size],
                  "horseRearArrow": pixel(scene, camera,
                                          Vector(record["groundAnchorWorld"]) + rear * 120, size)}
        registration.flag_mesh.hide_render = False
        mesh = baked_flag.data
        bpy.data.objects.remove(baked_flag, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        meta = {"schema": SCHEMA, "key": key, "sourceKey": key,
                "baseJobSha256": idle.FROZEN_JOB_SHA256.lower(),
                "pixelsPerUnit": job["settings"]["pixelsPerUnit"], "samples": opt.samples,
                "nativeAliases": [item["sprite"] for item in groups_by_key[key]],
                "donorClip": opt.action, "donorDirection": direction,
                "targetPhaseFraction": record["targetPhaseFraction"],
                "sourceFrames": record["sourceFrames"],
                "pivotBottomOrigin": [pivot.x, pivot.y],
                "shadowGroups": ["rider", "horse", "shield"], "shadowTriangleCount": len(shadow),
                "frozenRawMetaSha256": target.sha256(frozen_raw / "meta" / f"{key}.json"),
                "frozenShadowSha256": frozen_meta["outputs"]["shadow"]["sha256"],
                "carry": {"elevationDegrees": CARRY_ELEVATION, "azimuthDegrees": CARRY_AZIMUTH,
                          "flagSide": FLAG_SIDE, "clothDrape": opt.cloth_drape,
                          "windRollDegrees": opt.wind_roll_degrees,
                          "pennantScale": job["settings"]["pennantScale"]},
                "spear": spear, "horse": horse_axes, "pennantRootError": root_error,
                "flagEdgeAlignment": edge_alignment, "flagEdgeContact": edge_contact,
                "flagWind": wind, "freeClothDrape": drape, "rearward": rearward,
                "flagMinWorldZ": flag_min_z, "projectedBounds": limits,
                "projectedPixels": pixels,
                "outputs": {
                    "color": {"file": str(color.relative_to(raw)), "sha256": target.sha256(color)},
                    "mask": {"file": str(mask.relative_to(raw)), "sha256": target.sha256(mask)},
                    "shadow": {"file": str(shadow_path.relative_to(raw)),
                               "sha256": target.sha256(shadow_path)}}}
        if meta["outputs"]["shadow"]["sha256"] != meta["frozenShadowSha256"]:
            raise RuntimeError(f"Copied shadow hash differs: {key}")
        target.write_json_atomic(meta_path, meta)
        rows.append(meta)
        print(f"HOBILAR_CARRY_RAW={key} rear={rearward['rearProjection']:.1f} "
              f"gap={rearward['minClothToRiderDistance']:.1f}", flush=True)
    summary = {"schema": "hobilar-mounted-carry-manifest-v1", "action": opt.action,
               "mode": opt.mode, "samples": opt.samples,
               "status": "offline candidate only; no atlas install or game change",
               "frozenJobSha256": idle.FROZEN_JOB_SHA256.lower(),
               "keys": [row["key"] for row in rows], "skippedExisting": skipped,
               "minRearProjection": min(row["rearward"]["rearProjection"] for row in rows),
               "minClothToRiderDistance": min(row["rearward"]["minClothToRiderDistance"] for row in rows),
               "maxRootContactError": max(max(row["flagEdgeContact"]["endpointErrors"] +
                                              [row["freeClothDrape"]["maxActualShaftContactError"]])
                                          for row in rows)}
    target.write_json_atomic(manifest_path, summary)
    print("HOBILAR_CARRY_MANIFEST=" + str(manifest_path), flush=True)


if __name__ == "__main__":
    main()
