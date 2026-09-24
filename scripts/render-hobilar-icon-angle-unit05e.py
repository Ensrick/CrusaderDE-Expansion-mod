"""UNIT-05e: actual Stronghold 2 Hobilar 3D portrait for Barracks/editor UI.

Use the guarded scripts/run-hobilar-icon-angle-unit05e.ps1 wrapper. The frozen
world-sprite job, atlas, native frame mapping and installed game remain untouched.
The native rider/horse action may be stationary attack or neutral lc_idle_1;
the latter shows the mounted shield and avoids an attack-twisted torso. The
optional full native carry spear preserves the approved world grip and angle;
both spear modes keep the flag on its opposite-surface shaft edge with a
rearward roll and four pinned seam vertices.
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
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402
import hobilar_mount  # noqa: E402

carry_spec = importlib.util.spec_from_file_location(
    "hobilar_icon_carry_helpers", ROOT / "scripts/render-hobilar-mounted-carry.py")
carry = importlib.util.module_from_spec(carry_spec)
carry_spec.loader.exec_module(carry)
idle = carry.idle
FLAG_SIDE = carry.FLAG_SIDE


def portrait_rear_shaft_anchor(lance: list[bpy.types.Object], z: float) -> Vector:
    """Tie to the approved -Y wood edge at a portrait-only height.

    The shortened UI spear leaves almost no wood above the world Z200 tie.
    A larger portrait cloth must move its seam *along the same shaft edge*;
    using a centerline, the +Y edge, or a free-floating flag is forbidden.
    """
    mesh = next(obj for obj in lance if obj.type == "MESH")
    indices = idle.SHAFT_EDGES[FLAG_SIDE]
    if not any(set(edge.vertices) == set(indices) for edge in mesh.data.edges):
        raise RuntimeError(f"Donor {indices} no longer form the rear wood-shaft edge")
    lower, upper = (mesh.data.vertices[index].co for index in indices)
    t = (z - lower.z) / (upper.z - lower.z)
    if not 0 <= t <= 1:
        raise RuntimeError("Portrait flag tie falls outside the rear shaft edge")
    surface = lower.lerp(upper, t)
    # The tapered shaft's rear edge shifts from X7.33 at Z200 to X5.98 at
    # Z175; both positions are on the same measured mesh edge 15→6.
    if not (4.5 <= surface.x <= 8.5 and -5.0 <= surface.y <= -2.0):
        raise RuntimeError(f"Portrait flag tie left the approved -Y surface: {list(surface)}")
    return surface


def place_native_forearm_shield(rig: bpy.types.Object,
                                shield: list[bpy.types.Object],
                                outward_offset: float = 2.0) -> dict:
    """Use UNIT-05r's SH2-native forearm frame for this static UI portrait.

    The frozen v2 aimed-X mount leaves the shield visibly detached from the arm.
    This copies the approved v4 world transform without changing that world art:
    shield-local axes follow `Bip01 L Forearm`, plus two donor units outward.
    """
    mesh = next(obj for obj in shield if obj.type == "MESH")
    forearm = rig.pose.bones.get("Bip01 L Forearm")
    hand = rig.pose.bones.get("Bip01 L Hand")
    chest = rig.pose.bones.get("Bip01 Spine1")
    if forearm is None or hand is None or chest is None:
        raise RuntimeError("Native shield frame or arm/chest landmarks missing")
    world = rig.matrix_world @ forearm.matrix
    local = [vertex.co for vertex in mesh.data.vertices]
    extents = [max(q[i] for q in local) - min(q[i] for q in local) for i in range(3)]
    thin = extents.index(min(extents))
    axis = Vector([1.0 if i == thin else 0.0 for i in range(3)])
    centre_world = world @ (sum(local, Vector()) / len(local))
    chest_world = rig.matrix_world @ chest.head
    normal_world = (world.to_3x3() @ axis).normalized()
    sign = 1.0 if normal_world.dot(centre_world - chest_world) > 0 else -1.0
    mesh.matrix_world = world @ Matrix.Translation(axis * sign * outward_offset)
    bpy.context.view_layer.update()
    elbow_world = rig.matrix_world @ forearm.head
    wrist_world = rig.matrix_world @ hand.head
    strap_world = mesh.matrix_world @ Vector((0, 0, 0))
    segment = wrist_world - elbow_world
    t = max(0.0, min(1.0, (strap_world - elbow_world).dot(segment) / segment.length_squared))
    strap_gap = (strap_world - (elbow_world + segment * t)).length
    if strap_gap > 3.0:
        raise RuntimeError(f"Native shield strap left rider forearm: {strap_gap:.3f}")
    return {"mode": "native", "outwardOffset": outward_offset,
            "thinLocalAxis": "XYZ"[thin], "sign": sign,
            "strapToForearmAxis": strap_gap, "strapForearmParam": t}


def icon_shaft_surface_strip(registration: FlagRegistration, length_factor: float,
                             side: str = "baseline") -> tuple[Vector, Vector, Vector]:
    """The approved wood-edge check with its 300-unit minimum scaled for this UI spear."""
    mesh = registration.lance_mesh
    edge_indices = idle.SHAFT_EDGES[side]
    if not any(set(edge.vertices) == set(edge_indices) for edge in mesh.data.edges):
        raise RuntimeError(f"Donor {edge_indices} no longer form a real wood-shaft edge")
    lower, upper = (mesh.matrix_world @ mesh.data.vertices[index].co for index in edge_indices)
    strip = upper - lower
    minimum = 300 * length_factor
    if strip.length < minimum:
        raise RuntimeError(f"Portrait wood strip {strip.length:.3f} < {minimum:.3f}")
    return lower, upper, strip.normalized()


def bake_icon_draped_flag(registration: FlagRegistration, amount: float,
                          length_factor: float, side: str) -> tuple[bpy.types.Object, dict]:
    """Approved four-pin drape with a length check scaled for the UI-only spear.

    This mirrors idle.bake_draped_flag. The donor's 40-unit minimum would reject
    an intentionally half-size portrait cloth, so only that minimum is scaled.
    The four root pins, UV/topology, triangle, ground and shaft-contact checks
    remain unchanged.
    """
    original = registration.flag_mesh
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = original.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=deps)
    if len(mesh.vertices) != 22 or len(mesh.polygons) != 18 or mesh.uv_layers.active is None:
        raise RuntimeError("Evaluated donor pennant topology/UV changed")
    baked = bpy.data.objects.new("HobilarIconDrapedPennant", mesh)
    bpy.context.collection.objects.link(baked)
    baked.matrix_world = original.matrix_world.copy()
    before = [baked.matrix_world @ vertex.co for vertex in mesh.vertices]
    root = (before[0] + before[4]) / 2
    tip = (before[1] + before[3]) / 2
    current = tip - root
    length = current.length
    minimum = 40 * length_factor
    if length < minimum:
        raise RuntimeError(f"Scaled donor pennant free length {length:.4f} < {minimum:.4f}")
    target_direction = (current.normalized() * (1 - amount) +
                        Vector((0, 0, -1)) * amount).normalized()
    displacement = target_direction * length - current
    source_y = [vertex.co.y for vertex in original.data.vertices]
    root_y = (source_y[0] + source_y[4]) / 2
    tip_y = (source_y[1] + source_y[3]) / 2
    if not 115 <= tip_y - root_y <= 135:
        raise RuntimeError("Unexpected donor pennant rest-length columns")
    fixed = {0, 4, 19, 20}
    inverse = baked.matrix_world.inverted()
    for index, vertex in enumerate(mesh.vertices):
        t = min(1.0, max(0.0, (source_y[index] - root_y) / (tip_y - root_y)))
        weight = 0.0 if index in fixed else t * t * (3 - 2 * t)
        vertex.co = inverse @ (before[index] + displacement * weight)
    mesh.update()
    after = [baked.matrix_world @ vertex.co for vertex in mesh.vertices]
    area_ratios = []
    normal_dots = []
    for polygon in mesh.polygons:
        if len(polygon.vertices) != 3:
            raise RuntimeError("Pennant triangulation changed")
        indices = list(polygon.vertices)
        old_cross = (before[indices[1]] - before[indices[0]]).cross(
            before[indices[2]] - before[indices[0]])
        new_cross = (after[indices[1]] - after[indices[0]]).cross(
            after[indices[2]] - after[indices[0]])
        if old_cross.length < 1e-4 or new_cross.length < 1e-4:
            raise RuntimeError("Draped pennant contains a collapsed triangle")
        area_ratios.append(new_cross.length / old_cross.length)
        normal_dots.append(old_cross.normalized().dot(new_cross.normalized()))
    edge_ratios = []
    for edge in mesh.edges:
        a, b = edge.vertices
        old_length = (before[a] - before[b]).length
        new_length = (after[a] - after[b]).length
        if old_length > 1e-4:
            edge_ratios.append(new_length / old_length)
    pinned_error = max((after[index] - before[index]).length for index in fixed)
    duplicate_error = max((after[a] - after[b]).length for a, b in ((0, 20), (4, 19)))
    contact = idle.edge_contact_after_scale(registration, side=side)
    shaft_error = max((after[index] - Vector(contact[target])).length
                      for index, target in ((0, "shaftLower"), (20, "shaftLower"),
                                            (4, "shaftUpper"), (19, "shaftUpper")))
    if pinned_error > 0.0001 or duplicate_error > 0.0001 or shaft_error > 0.05:
        raise RuntimeError(f"Draped cloth lost four-point shaft pin: "
                           f"{pinned_error}, {duplicate_error}, {shaft_error}")
    if min(point.z for point in after) < -0.05:
        raise RuntimeError("Draped pennant passes below ground")
    original.hide_render = True
    return baked, {"amount": amount, "currentTip": list(tip),
                   "drapedTip": list((after[1] + after[3]) / 2),
                   "root": list(root), "rootEdgePinnedVertexIds": sorted(fixed),
                   "maxPinnedVertexDisplacement": pinned_error,
                   "maxFrontBackRootDuplicateError": duplicate_error,
                   "maxActualShaftContactError": shaft_error,
                   "triangleAreaRatioRange": [min(area_ratios), max(area_ratios)],
                   "faceNormalDotRange": [min(normal_dots), max(normal_dots)],
                   "edgeLengthRatioRange": [min(edge_ratios), max(edge_ratios)],
                   "vertices": len(mesh.vertices), "faces": len(mesh.polygons),
                   "uvLoopCount": len(mesh.uv_layers.active.data),
                   "minimumFreeLength": minimum}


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


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--phase", type=int, choices=range(18), default=4)
    parser.add_argument("--pose-clip", choices=("lc_stationary_attack", "lc_idle_1"),
                        default="lc_stationary_attack")
    parser.add_argument("--yaw", type=float, default=300.0)
    parser.add_argument("--elevation", type=float, default=30.0)
    parser.add_argument("--camera-distance", type=float, default=750.0)
    parser.add_argument("--projection", choices=("orthographic", "perspective"),
                        default="orthographic",
                        help="Portrait-only lens; perspective matches the accepted ortho target-plane span")
    parser.add_argument("--forward-lean", type=float, default=0.2)
    parser.add_argument("--lance-length", type=float, default=1.0)
    parser.add_argument("--spear-mode", choices=("portrait-upright", "native-carry"),
                        default="portrait-upright")
    parser.add_argument("--flag-anchor", choices=("opposite-surface",), default="opposite-surface")
    parser.add_argument("--flag-anchor-z", type=float, default=200.0,
                        help="Portrait-only tie height on the same opposite-surface shaft edge")
    parser.add_argument("--flag-scale", type=float, default=None,
                        help="Optional portrait-only cloth scale; default follows shortened spear")
    parser.add_argument("--shield-mount", choices=("installed", "native-offset2"),
                        default="installed")
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or not out.name.startswith("portrait-pose-"):
        raise ValueError("Output must be a fresh output/sh2-hobilar/portrait-pose-* directory")
    if out.exists():
        raise FileExistsError(out)
    if (not 0 <= opt.yaw < 360 or not 4 <= opt.elevation <= 40 or
            not 0 <= opt.forward_lean <= 0.6 or not 0.5 <= opt.lance_length <= 1.0 or
            opt.flag_anchor != "opposite-surface" or
            not (600 if opt.projection == "perspective" else 700) <= opt.camera_distance <=
                (1600 if opt.projection == "perspective" else 1000) or
            (opt.pose_clip == "lc_idle_1" and opt.phase > 11) or
            (opt.spear_mode == "native-carry" and opt.lance_length != 1.0) or
            not 140 <= opt.flag_anchor_z <= 200 or
            (opt.flag_scale is not None and not 0.2 <= opt.flag_scale <= 0.85)):
        raise ValueError("Portrait camera, spear lean or flag anchor outside review range")
    idle.shaft_surface_strip = lambda registration, side="baseline": icon_shaft_surface_strip(
        registration, opt.lance_length, side)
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
    action = next(row for row in batch["actions"] if row["name"] == opt.pose_clip)
    files = plan["donorFiles"][opt.pose_clip]
    geometry = plan["geometry"]

    sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore  # noqa: E402
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera_recipe = target.camera_settings(plan)
    camera = sample.setup_camera(camera_recipe)
    camera_target = Vector(camera_recipe["settings"]["cameraTargetWorld"])
    distance = opt.camera_distance
    camera.location = camera_target + Vector((0, -distance,
                                              distance * math.tan(math.radians(opt.elevation))))
    camera.rotation_euler = (camera_target - camera.location).to_track_quat("-Z", "Y").to_euler()
    # Keep the accepted +35°/6° orthographic portrait's target-plane span as
    # the comparator. In perspective, reducing distance widens the lens while
    # making the near head genuinely larger than the far rump. For a square
    # sensor the FOV is 2 atan(span / (2 * target-plane distance)).
    comparison_span = camera.data.ortho_scale * 850.0 / 750.0
    if opt.projection == "perspective":
        target_distance = (camera.location - camera_target).length
        camera.data.type = "PERSP"
        camera.data.sensor_fit = "HORIZONTAL"
        camera.data.sensor_width = 36.0
        camera.data.lens = camera.data.sensor_width * target_distance / comparison_span
        camera.data.clip_end = max(camera.data.clip_end, opt.camera_distance * 10)
    else:
        # Merely moving an orthographic camera does not widen its projection.
        # Preserve all previous portrait results at their chosen distance.
        camera.data.ortho_scale *= opt.camera_distance / 750.0
    proof.configure_cycles(job["settings"]["cyclesSamples"])
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    orbit = Matrix.Rotation(math.radians(opt.yaw), 4, "Z")
    for obj in [camera] + lights:
        obj.matrix_world = orbit @ obj.matrix_world
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    # The approved carry art samples the idle pennant clip even for a rider
    # stationary-attack pose; the attack clip's cloth is not the accepted source.
    idle_files = plan["donorFiles"]["lc_idle_1"]
    flag = motion.import_gr2(Path(idle_files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    sample.assign_action(rig, repeats=2 if opt.pose_clip == "lc_idle_1" else 1)
    sample.assign_action(motion.rig_of(horse, "horse"), freeze="freeze" in action["horseTiming"])
    sample.assign_action(motion.rig_of(flag, "flag"))
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    boot_audit = art.taper_boots(rider_mesh, job["settings"]["bootScale"])
    smoothing = [art.smooth_mesh(obj, job["settings"]["smoothFactor"])
                 for group in (rider, horse) for obj in group if obj.type == "MESH"]
    phase_count = 12 if opt.pose_clip == "lc_idle_1" else 17
    timeline = Fraction(1, 1) + 100 * Fraction(opt.phase, phase_count)
    whole = timeline.numerator // timeline.denominator
    bpy.context.scene.frame_set(whole, subframe=float(timeline - whole))
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    shield_mount = ({"mode": "installed"} if opt.shield_mount == "installed" else
                    place_native_forearm_shield(rig, shield, 2.0))
    if opt.spear_mode == "native-carry":
        # Same full-size Prop1 grip, 62-degree elevation and installed idle
        # azimuth as the approved world carry. The portrait changes only the
        # camera and shield presentation, never the gameplay spear geometry.
        mount_lance_forward(rig, lance)
        spear = carry.set_carry(lance)
        spear["portraitLengthFactor"] = 1.0
        spear["mode"] = "native-carry"
    else:
        spear = mount_upright_lance(rig, lance, opt.forward_lean, opt.lance_length)
        spear["mode"] = "portrait-upright"
    anchor = (idle.shaft_edge_anchor(lance, FLAG_SIDE)
              if opt.flag_anchor_z == idle.EDGE_ANCHOR_Z else
              portrait_rear_shaft_anchor(lance, opt.flag_anchor_z))
    registration = FlagRegistration(flag, lance, anchor_local=anchor)
    pennant = registration.align_current_frame(rotate_trailing=False)
    if pennant["rootError"] > 0.05:
        raise RuntimeError(f"Detached portrait pennant: {pennant}")
    edge_alignment = idle.align_flag_edge(registration, flag, FLAG_SIDE)
    horse_forward, horse_axes = carry.horse_forward(motion.rig_of(horse, "horse"))
    wind = carry.roll_flag_rear(registration, flag, -horse_forward, 0.0)
    root = registration.lance_mesh.matrix_world @ registration.anchor_local
    # The default UI-only cloth is reduced with its shortened spear so the
    # approved Z200 seam stays beneath the tip. A larger portrait-only cloth
    # requires a lower tie on the same rear wood edge; contact is validated.
    icon_flag_scale = (job["settings"]["pennantScale"] * opt.lance_length
                       if opt.flag_scale is None else opt.flag_scale)
    scale = Matrix.Translation(root) @ Matrix.Scale(icon_flag_scale, 4) @ Matrix.Translation(-root)
    for obj in flag:
        obj.matrix_world = scale @ obj.matrix_world
    bpy.context.view_layer.update()
    scaled_root, _ = registration._flag_root_tip()
    if (scaled_root - root).length > 0.05:
        raise RuntimeError("Portrait pennant lost its spear attachment")
    edge_contact = idle.edge_contact_after_scale(registration, side=FLAG_SIDE)
    baked_flag, drape = bake_icon_draped_flag(registration, 0.3, opt.lance_length, FLAG_SIDE)
    if max(edge_contact["endpointErrors"]) > 0.05 or drape["maxActualShaftContactError"] > 0.05:
        raise RuntimeError("Portrait pennant root edge detached from the spear")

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
    baked_flag.data.materials.clear()
    baked_flag.data.materials.append(beauty[registration.flag_mesh.name][0][0])
    for polygon in baked_flag.data.polygons:
        polygon.material_index = 0
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = job["settings"]["look"]
    base.render_png(color_path)
    base.restore_materials(groups, mask)
    baked_flag.data.materials.clear()
    baked_flag.data.materials.append(mask[registration.flag_mesh.name][0][0])
    for polygon in baked_flag.data.polygons:
        polygon.material_index = 0
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    base.render_png(mask_path)
    (out / "manifest.json").write_text(json.dumps({
        "schema": "hobilar-v2-portrait-pose-v1",
        "purpose": "Barracks icon-only actual SH2 3D pose; world atlas unchanged",
        "sourceJob": str(job_path), "sourceJobSha256": target.sha256(job_path),
        "action": opt.pose_clip, "phase": [opt.phase, phase_count],
        "cameraElevationDegrees": opt.elevation,
        "cameraYawDegrees": opt.yaw, "cameraDistance": opt.camera_distance,
        "cameraProjection": opt.projection,
        "cameraOrthoScale": (camera.data.ortho_scale if opt.projection == "orthographic" else None),
        "cameraOrthoScaleFactor": (opt.camera_distance / 750.0
                                   if opt.projection == "orthographic" else None),
        "comparisonOrthoScaleAtTarget": comparison_span,
        "cameraLensMillimeters": (camera.data.lens if opt.projection == "perspective" else None),
        "cameraSensorWidthMillimeters": (camera.data.sensor_width
                                          if opt.projection == "perspective" else None),
        "cameraHorizontalFovDegrees": (math.degrees(camera.data.angle_x)
                                       if opt.projection == "perspective" else None),
        "cameraVerticalFovDegrees": (math.degrees(camera.data.angle_y)
                                     if opt.projection == "perspective" else None),
        "forwardLean": opt.forward_lean,
        "flagClip": "lc_idle_1", "flagTrailing": False,
        "flagAnchorPolicy": opt.flag_anchor, "flagAnchorLanceLocal": list(anchor),
        "flagAnchorLocalZ": opt.flag_anchor_z,
        "shieldMount": shield_mount,
        "spear": spear, "pennant": pennant,
        "flagEdgeAlignment": edge_alignment, "flagWind": wind,
        "iconFlagScale": icon_flag_scale,
        "flagEdgeContact": edge_contact, "flagDrape": drape,
        "horseAxes": horse_axes, "bootTaper": boot_audit, "smoothing": smoothing,
        "outputs": {
            "color": {"file": color_path.name, "sha256": target.sha256(color_path)},
            "mask": {"file": mask_path.name, "sha256": target.sha256(mask_path)}
        }
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_PORTRAIT_POSE=" + str(out / "manifest.json"), flush=True)


if __name__ == "__main__":
    main()
