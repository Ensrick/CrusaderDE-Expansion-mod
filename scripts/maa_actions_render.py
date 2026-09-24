"""Offline Men-at-Arms animation proof. Run only in hidden Blender, coordinated by root.

Example (PowerShell):
  & $blender --background --factory-startup --threads 2 --python scripts/maa_actions_render.py -- --quality draft

This does not install anything into SHCDE. It uses the user's local SC2 donor data and
downloaded props, then writes review frames to ignored output/shc2-men-at-arms.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from read_ranger_animations import read_animation
import maa_props_setup as props_setup
import maa_draw_transition as draw_transition

MODEL = ROOT / "output/shc2-men-at-arms/uv-guide-v1/man_of_arms-model.json"
ANIMATION = ROOT / "source-assets/animations/characters/soldier_master.anim"
SWORDSMAN_ANIMATION = ROOT / "source-assets/animations/characters/soldier_master_02.anim"
DIFFUSE = ROOT / "output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/maa-neutral-diffuse.png"
TEAM_MASK = ROOT / "output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/maa-team-uvmask.png"
STAB_BLEND_SECONDS = 0.45
STAB_BLEND_STEPS = 4
THROW_HANDOFF_SECONDS = 0.16
THROW_HANDOFF_STEPS = 2
BLOCK_RAISE_SECONDS = 0.15
BLOCK_HOLD_SECONDS = 0.20
BLOCK_RECOVERY_SECONDS = 0.20
# One stationary defensive key from the SC2 Swordsman. The source animation
# includes a large backward dodge; only the named left-arm pose is borrowed.
BLOCK_DONOR_CLIP = "soldier.swordsman.defend_front_02"
BLOCK_REFERENCE_IDLE = "soldier.swordsman.idle_01"
BLOCK_DONOR_SECONDS = 1.11
BLOCK_BONES = ("Bip01 L Clavicle", "Bip01 L UpperArm", "Bip01 L Forearm",
               "Bip01 L Hand")
BLOCK_ACTIONS = ("shield_block", "sword_block")
SWORDSMAN_ATTACK_ACTIONS = ("sword_swing_swordsman", "sword_stab_swordsman")
SWORDSMAN_ATTACK_ENTRY_SECONDS = 0.18
SWORDSMAN_ATTACK_RECOVERY_SECONDS = 0.22
SWORDSMAN_ATTACK_BLEND_STEPS = 3
GUARD_IDLE_ACTIONS = ("idle", "sword_idle")
GUARD_WALK_ACTIONS = ("walk", "sword_walk")
GUARD_WALK_NATIVE_SWING = 0.12
# Relative to the animated left shoulder, in the SC2 model's armature axes.
# Widen the elbow and open the forearm so the shield-bearing hand does not
# fold back across the chest and the lower shield clears the walking legs.
# Both vectors are renormalized to each sampled clip's actual limb lengths.
GUARD_ELBOW_FROM_SHOULDER = Vector((21.000, -10.230, -19.824))
GUARD_WRIST_FROM_ELBOW = Vector((-13.500, -17.815, 2.969))
# Spine is deliberately excluded: both MAA thighs descend from it, so donor
# spine rotation would drag the legs despite their own local poses staying put.
SWORDSMAN_ATTACK_BONES = (
    "Bip01 Spine1", "Bip01 Neck", "Bip01 Head",
    "Bip01 L Clavicle", "Bip01 L UpperArm", "Bip01 L Forearm", "Bip01 L Hand",
    "Bip01 R Clavicle", "Bip01 R UpperArm", "Bip01 R Forearm", "Bip01 R Hand",
)

# The original Men-at-Arms attacks are sword motions. The generic stab has
# separate left and right hands and is a candidate for spear and sword thrusts.
# "Candidate" matters: prop clearance must be judged in these actual frames.
SEQUENCES = (
    ("idle", "soldier.man_of_arms.attack_idle_01", "spear"),
    ("walk", "soldier.man_of_arms.walk_01", "spear"),
    ("sword_idle", "soldier.man_of_arms.attack_idle_01", "sword"),
    ("sword_walk", "soldier.man_of_arms.walk_01", "sword"),
    ("spear_thrust", "soldier.generic.attack_stab", "spear"),
    ("spear_thrust_native_alt", "soldier.man_of_arms.attack_front_02", "spear"),
    ("spear_throw", "soldier.spearman.spear_throw", "spear_throw"),
    ("sword_swing", "soldier.man_of_arms.attack_front_01", "sword"),
    ("sword_stab", "soldier.generic.attack_stab", "sword"),
    ("sword_swing_swordsman", "soldier.swordsman.attack_side_01", "sword"),
    ("sword_stab_swordsman", "soldier.swordsman.attack_front_01", "sword"),
    ("shield_block", BLOCK_DONOR_CLIP, "spear"),
    ("sword_block", BLOCK_DONOR_CLIP, "sword"),
    ("draw_sword", "soldier.man_of_arms.attack_idle_01", "draw"),
    ("sheath_sword", "soldier.man_of_arms.attack_idle_01", "sheathe"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vision_matrix(t, q):
    """Vision quaternion convention is opposite Blender's (verified on Ranger bind pose)."""
    return Matrix.Translation(Vector(t)) @ Quaternion((q[3], q[0], q[1], q[2])).conjugated().to_matrix().to_4x4()


TEAM_PREVIEW = {
    "red": (0.84, 0.10, 0.16, 1.0),
    "blue": (0.10, 0.30, 0.82, 1.0),
}


def setup_body(model, team_color):
    mesh = bpy.data.meshes.new("MAA_BodyMesh")
    ids = model["indices"]
    mesh.from_pydata(model["positions"], [], [ids[i:i + 3] for i in range(0, len(ids), 3)])
    mesh.update()
    body = bpy.data.objects.new("MAA_Body", mesh)
    bpy.context.collection.objects.link(body)
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        u, v = model["uv"][loop.vertex_index]
        uv.data[loop.index].uv = (u, 1 - v)
    for face in mesh.polygons:
        face.use_smooth = True

    mat = bpy.data.materials.new("MAA neutral with red team proof")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.76
    diffuse = nodes.new("ShaderNodeTexImage")
    diffuse.image = bpy.data.images.load(str(DIFFUSE), check_existing=True)
    mask = nodes.new("ShaderNodeTexImage")
    mask.image = bpy.data.images.load(str(TEAM_MASK), check_existing=True)
    mask.image.colorspace_settings.name = "Non-Color"
    team = nodes.new("ShaderNodeRGB")
    team.outputs[0].default_value = team_color
    tinted = nodes.new("ShaderNodeMixRGB")
    tinted.blend_type = "MULTIPLY"
    tinted.inputs[0].default_value = 1
    links.new(diffuse.outputs["Color"], tinted.inputs[1])
    links.new(team.outputs[0], tinted.inputs[2])
    mix = nodes.new("ShaderNodeMixRGB")
    links.new(mask.outputs["Color"], mix.inputs[0])
    links.new(diffuse.outputs["Color"], mix.inputs[1])
    links.new(tinted.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], shader.inputs["Base Color"])
    mesh.materials.append(mat)

    arm = bpy.data.armatures.new("MAA_Skeleton")
    rig = bpy.data.objects.new("MAA_Rig", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    accumulated = []
    for name, parent, _inv_t, _inv_q, t, q in model["bones"]:
        local = vision_matrix(t, q)
        world = local if parent == -1 else accumulated[parent] @ local
        accumulated.append(world)
        bone = arm.edit_bones.new(name)
        bone.head = world.translation
        bone.tail = bone.head + world.to_3x3() @ Vector((0, 8, 0))
        bone.matrix = world
        if parent != -1:
            bone.parent = arm.edit_bones[model["bones"][parent][0]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for name, *_ in model["bones"]:
        body.vertex_groups.new(name=name)
    for vertex, weights in enumerate(model["weights"]):
        for bone, weight in weights:
            body.vertex_groups[bone].add([vertex], weight, "REPLACE")
    mod = body.modifiers.new("MAA_Skin", "ARMATURE")
    mod.object = rig
    body.parent = rig
    return body, rig


def sample_track(track, seconds):
    times = [key["time"] for key in track]
    index = bisect.bisect_right(times, seconds)
    if index <= 0:
        return track[0]["values"], track[0]["values"], 0.0
    if index >= len(track):
        return track[-1]["values"], track[-1]["values"], 0.0
    left, right = track[index - 1], track[index]
    amount = (seconds - left["time"]) / (right["time"] - left["time"])
    return left["values"], right["values"], amount


def pose_bases(model, animation, clip, seconds):
    left_p, right_p, fraction_p = sample_track(clip["positions"], seconds)
    left_q, right_q, fraction_q = sample_track(clip["rotations"], seconds)
    assert abs(fraction_p - fraction_q) < 1e-4
    bone_index = {row[0]: i for i, row in enumerate(animation["bones"])}
    bases = {}
    for name, _parent, _inv_t, _inv_q, bind_t, bind_q in model["bones"]:
        i = bone_index[name]
        position = Vector(left_p[i]).lerp(Vector(right_p[i]), fraction_p)
        q0 = Quaternion((left_q[i][3], left_q[i][0], left_q[i][1], left_q[i][2])).conjugated()
        q1 = Quaternion((right_q[i][3], right_q[i][0], right_q[i][1], right_q[i][2])).conjugated()
        rotation = q0.slerp(q1, fraction_q)
        target = Matrix.Translation(position) @ rotation.to_matrix().to_4x4()
        basis = vision_matrix(bind_t, bind_q).inverted() @ target
        bases[name] = basis
    return bases


def apply_bases(rig, bases):
    if set(bases) != set(rig.pose.bones.keys()):
        raise ValueError("A pose sample must replace every rig bone")
    for name, basis in bases.items():
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = basis
    bpy.context.view_layer.update()


def sample_pose(rig, model, animation, clip, seconds):
    apply_bases(rig, pose_bases(model, animation, clip, seconds))


def blend_pose(rig, from_bases, to_bases, weight):
    """Smoothly connect the donor stab's high guard to native MAA attack idle."""
    weight = weight * weight * (3 - 2 * weight)
    result = {}
    for name in from_bases:
        p0, q0, s0 = from_bases[name].decompose()
        p1, q1, s1 = to_bases[name].decompose()
        result[name] = Matrix.LocRotScale(p0.lerp(p1, weight), q0.slerp(q1, weight),
                                          s0.lerp(s1, weight))
    apply_bases(rig, result)


def fit_left_arm_to_guard(rig, native_swing=0.0):
    """Pose the arm through the shield cuff and grip, keeping donor limb lengths.

    The plate is mounted rigidly to the forearm. Moving that forearm toward a
    near-horizontal guard while the plate remains upright requires a new
    *fixed* shell-to-forearm offset, calibrated once by setup_props(). Walk
    frames retain a small fraction of their native arm motion for natural bob.
    """
    if not 0.0 <= native_swing <= 1.0:
        raise ValueError("native_swing must be between zero and one")
    upper = rig.pose.bones["Bip01 L UpperArm"]
    forearm = rig.pose.bones["Bip01 L Forearm"]
    hand = rig.pose.bones["Bip01 L Hand"]
    shoulder = upper.head.copy()
    elbow = forearm.head.copy()
    wrist = hand.head.copy()
    native_upper = elbow - shoulder
    native_lower = wrist - elbow
    if min(native_upper.length, native_lower.length) < 1.0:
        raise ValueError("Left-arm donor joint positions are degenerate")
    desired_upper = GUARD_ELBOW_FROM_SHOULDER.lerp(native_upper, native_swing)
    desired_upper.normalize()
    desired_upper *= native_upper.length
    upper_turn = native_upper.rotation_difference(desired_upper)
    upper.matrix = (Matrix.Translation(shoulder)
                    @ upper_turn.to_matrix().to_4x4()
                    @ Matrix.Translation(-shoulder) @ upper.matrix)
    bpy.context.view_layer.update()

    # The parent turn carries the lower arm too. Aim from its NEW elbow to a
    # wrist target while preserving the forearm length and current roll.
    forearm = rig.pose.bones["Bip01 L Forearm"]
    elbow = forearm.head.copy()
    current_lower = hand.head - elbow
    desired_lower = GUARD_WRIST_FROM_ELBOW.lerp(native_lower, native_swing)
    desired_lower.normalize()
    desired_lower *= current_lower.length
    lower_turn = current_lower.rotation_difference(desired_lower)
    forearm.matrix = (Matrix.Translation(elbow)
                      @ lower_turn.to_matrix().to_4x4()
                      @ Matrix.Translation(-elbow) @ forearm.matrix)
    bpy.context.view_layer.update()


def left_arm_guard_audit(rig):
    upper = rig.pose.bones["Bip01 L UpperArm"]
    forearm = rig.pose.bones["Bip01 L Forearm"]
    hand = rig.pose.bones["Bip01 L Hand"]
    shoulder, elbow, wrist = upper.head, forearm.head, hand.head
    direction = wrist - elbow
    return {"shoulder": [round(float(v), 4) for v in shoulder],
            "elbow": [round(float(v), 4) for v in elbow],
            "wrist": [round(float(v), 4) for v in wrist],
            "forearmAngleAboveHorizontalDegrees": round(math.degrees(
                math.atan2(direction.z, math.hypot(direction.x, direction.y))), 3),
            "upperArmLength": round(float((elbow - shoulder).length), 4),
            "forearmLength": round(float(direction.length), 4)}


def shield_leg_clearance_audit(body, props):
    """Check actual shield shell triangles against skinned leg triangles.

    The shield's leather cuff is deliberately excluded; the wooden shell and
    rim are what could cross the moving thighs or calves. The vertex distance
    is a sampled clearance, while BVH overlaps detect triangle intersections.
    """
    leg_names = {f"Bip01 {side} {part}" for side in ("L", "R")
                 for part in ("Thigh", "Calf", "Foot")}
    leg_group_ids = {group.index for group in body.vertex_groups
                     if group.name in leg_names}
    if len(leg_group_ids) != len(leg_names):
        raise RuntimeError("Men-at-Arms leg groups missing from shield audit")
    leg_vertices = {vertex.index for vertex in body.data.vertices
                    if sum(group.weight for group in vertex.groups
                           if group.group in leg_group_ids) >= 0.5}
    # Include the thigh/pelvis boundary: a triangle can intersect the shield
    # even if only one of its corners has a leg-majority weight.
    leg_triangles = [tuple(poly.vertices) for poly in body.data.polygons
                     if len(poly.vertices) == 3 and
                     any(index in leg_vertices for index in poly.vertices)]
    if not leg_triangles:
        raise RuntimeError("No weighted Men-at-Arms leg triangles for shield audit")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_body = body.evaluated_get(depsgraph)
    evaluated_mesh = evaluated_body.to_mesh()
    try:
        if len(evaluated_mesh.vertices) != len(body.data.vertices):
            raise RuntimeError("Skinned body topology changed during shield audit")
        if (len(evaluated_mesh.polygons) != len(body.data.polygons) or
                any(tuple(a.vertices) != tuple(b.vertices)
                    for a, b in zip(evaluated_mesh.polygons, body.data.polygons))):
            raise RuntimeError("Skinned body faces changed during shield audit")
        leg_points = [evaluated_body.matrix_world @ vertex.co
                      for vertex in evaluated_mesh.vertices]
        leg_tree = BVHTree.FromPolygons(leg_points, leg_triangles, all_triangles=True)
        shell_points = []
        shell_triangles = []
        for obj in props["_roots"]["shield"].children:
            if obj.type != "MESH":
                continue
            base = len(shell_points)
            shell_points.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
            shell_triangles.extend(tuple(base + index for index in poly.vertices)
                                   for poly in obj.data.polygons if len(poly.vertices) == 3)
        if not shell_triangles:
            raise RuntimeError("No shield shell triangles for leg audit")
        shield_tree = BVHTree.FromPolygons(shell_points, shell_triangles, all_triangles=True)
        overlaps = leg_tree.overlap(shield_tree)
        leg_used = {index for triangle in leg_triangles for index in triangle}
        shield_used = {index for triangle in shell_triangles for index in triangle}
        distances = [shield_tree.find_nearest(leg_points[index])[3] for index in leg_used]
        distances.extend(leg_tree.find_nearest(shell_points[index])[3]
                         for index in shield_used)
        if any(distance is None for distance in distances):
            raise RuntimeError("Shield/leg BVH returned an empty nearest result")
        return {"legTriangleCount": len(leg_triangles),
                "shieldTriangleCount": len(shell_triangles),
                "legShieldTriangleOverlapCount": len(overlaps),
                "legShieldMinimumSampledVertexDistanceUnits":
                    round(0.0 if overlaps else min(distances), 4)}
    finally:
        evaluated_body.to_mesh_clear()


def swordsman_guard_bases(maa_idle_bases, swordsman_animation):
    """Apply bind-corrected donor left-arm rotation to MAA idle, never donor root.

    Each animation's bind transform is removed by ``pose_bases`` first. The
    difference from Swordsman idle to its defensive key is then composed onto
    the MAA idle pose. Limb positions stay MAA-native, preserving proportions.
    Prop2 is deliberately absent: that root-child socket must follow the
    retargeted left hand, rather than a separately copied donor trajectory.
    """
    source_idle = pose_bases(swordsman_animation, swordsman_animation,
                             swordsman_animation["clips"][BLOCK_REFERENCE_IDLE], 0.0)
    source_guard = pose_bases(swordsman_animation, swordsman_animation,
                              swordsman_animation["clips"][BLOCK_DONOR_CLIP], BLOCK_DONOR_SECONDS)
    result = dict(maa_idle_bases)
    for name in BLOCK_BONES:
        base_position, base_rotation, base_scale = maa_idle_bases[name].decompose()
        _idle_position, idle_rotation, _idle_scale = source_idle[name].decompose()
        _guard_position, guard_rotation, _guard_scale = source_guard[name].decompose()
        rotation_delta = idle_rotation.inverted() @ guard_rotation
        result[name] = Matrix.LocRotScale(base_position, base_rotation @ rotation_delta,
                                          base_scale)
    return result


def swordsman_attack_bases(maa_idle_bases, source_idle_bases, source_attack_bases):
    """Borrow Swordsman upper-body rotation changes without its gait/root.

    Each source basis is already corrected for the Swordsman bind pose. The
    source-idle-to-attack local rotation delta is composed onto the MAA idle
    basis; translations remain from the MAA model to preserve limb lengths.
    Keeping MAA Spine and all lower-body bases untouched keeps feet planted.
    """
    result = dict(maa_idle_bases)
    for name in SWORDSMAN_ATTACK_BONES:
        base_position, base_rotation, base_scale = maa_idle_bases[name].decompose()
        _idle_position, idle_rotation, _idle_scale = source_idle_bases[name].decompose()
        _attack_position, attack_rotation, _attack_scale = source_attack_bases[name].decompose()
        result[name] = Matrix.LocRotScale(
            base_position, base_rotation @ (idle_rotation.inverted() @ attack_rotation),
            base_scale)
    return result


def align_prop_socket_to_hand(rig, socket_name, hand_name, hand_to_socket):
    """Maintain the idle hand grip even when the donor socket is root-child."""
    hand = rig.pose.bones[hand_name]
    socket = rig.pose.bones[socket_name]
    socket.matrix = hand.matrix @ hand_to_socket
    bpy.context.view_layer.update()


def align_shield_socket_to_hand(rig, hand_to_socket):
    """Keep the root-child Prop2 socket in the same grip as the moving hand."""
    align_prop_socket_to_hand(rig, "Bip01 Prop2", "Bip01 L Hand", hand_to_socket)


def setup_scene(quality, view, ortho_scale, focus):
    scene = bpy.context.scene
    # Blender 5.2 exposes EEVEE as BLENDER_EEVEE (NEXT was the 4.x identifier).
    scene.render.engine = "BLENDER_EEVEE" if quality == "full" else "BLENDER_WORKBENCH"
    if quality == "draft":
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "OBJECT"
        scene.display.shading.show_shadows = True
        scene.display.shading.show_cavity = True
    size = 640 if quality == "full" else 448
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 1.0 if quality == "full" else 0.0
    body_target = Vector((0, 0, 108))
    target = {
        "body": body_target,
        "left_forearm": Vector((40, -12, 128)),
        "left_hip": Vector((25, 4, 112)),
    }[focus]
    camera_data = bpy.data.cameras.new("MAA_ProofCamera")
    camera = bpy.data.objects.new("MAA_ProofCamera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = Vector({
        "three_quarter": (300, -550, 315),
        "front": (0, -625, 270),
        "side": (625, 0, 270),
        "back": (0, 625, 270),
        "rear_three_quarter": (300, 540, 270),
    }[view]) + target - body_target
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = ortho_scale
    scene.camera = camera
    if quality == "full":
        scene.world = bpy.data.worlds.new("MAA_ProofAmbient")
        scene.world.use_nodes = True
        ambient = scene.world.node_tree.nodes.get("Background")
        ambient.inputs["Color"].default_value = (0.55, 0.59, 0.65, 1.0)
        ambient.inputs["Strength"].default_value = 0.8
        for name, location, power, size in (
            ("MAA_Key", (-300, -400, 500), 3000000, 330),
            ("MAA_Fill", (300, -150, 350), 1200000, 420),
        ):
            light_data = bpy.data.lights.new(name, "AREA")
            light_data.energy = power
            light_data.size = size
            light = bpy.data.objects.new(name, light_data)
            bpy.context.collection.objects.link(light)
            light.location = location
            light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality", choices=("draft", "full"), default="draft")
    parser.add_argument("--view", choices=("three_quarter", "front", "side", "back", "rear_three_quarter"),
                        default="three_quarter", help="Offline fit-review camera, not DE calibration")
    parser.add_argument("--ortho-scale", type=float, default=350.0)
    parser.add_argument("--focus", choices=("body", "left_forearm", "left_hip"), default="body",
                        help="Diagnostic camera target; does not change model or prop placement")
    parser.add_argument("--hide-shield", action="store_true",
                        help="Diagnostic equipment fit view only; shield remains attached for audit")
    parser.add_argument("--team", choices=tuple(TEAM_PREVIEW), default="red",
                        help="Illustrative preview tint only; not a DE palette validation")
    parser.add_argument("--output", type=Path, default=ROOT / "output/shc2-men-at-arms/action-proofs-v1")
    parser.add_argument("--frames", type=int, default=12,
                        help="Base donor samples (including endpoints); transitions add samples. This is review, not production FPS.")
    parser.add_argument("--actions", nargs="+", choices=tuple(row[0] for row in SEQUENCES),
                        help="Optional bounded subset for a first proof; omit for all actions.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if args.frames < 5 or args.frames > 60:
        parser.error("--frames must be between 5 and 60")
    if args.ortho_scale < 100 or args.ortho_scale > 700:
        parser.error("--ortho-scale must be between 100 and 700")
    if args.output.exists():
        parser.error("Output already exists; choose a new versioned output folder")
    for p in (MODEL, ANIMATION, DIFFUSE, TEAM_MASK):
        if not p.is_file():
            parser.error("Missing local source: " + str(p))
    swordsman_actions = BLOCK_ACTIONS + SWORDSMAN_ATTACK_ACTIONS
    needs_swordsman = args.actions is None or any(name in args.actions for name in swordsman_actions)
    if needs_swordsman:
        if not SWORDSMAN_ANIMATION.is_file():
            parser.error("Missing local source: " + str(SWORDSMAN_ANIMATION))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    animation = read_animation(ANIMATION, prefix="")
    swordsman_animation = (read_animation(SWORDSMAN_ANIMATION, prefix="")
                           if needs_swordsman else None)
    names = {row[0] for row in animation["bones"]}
    if not all(row[0] in names for row in model["bones"]):
        raise ValueError("MAA model and soldier animation skeletons differ")
    chosen = [row for row in SEQUENCES if args.actions is None or row[0] in args.actions]
    for _name, clip_name, _mode in chosen:
        source_animation = swordsman_animation if _name in swordsman_actions else animation
        if clip_name not in source_animation["clips"]:
            raise ValueError("Missing donor clip " + clip_name)
    if swordsman_animation is not None:
        if BLOCK_REFERENCE_IDLE not in swordsman_animation["clips"]:
            raise ValueError("Missing donor reference idle " + BLOCK_REFERENCE_IDLE)
        if not all(name in {row[0] for row in swordsman_animation["bones"]}
                   for name in BLOCK_BONES):
            raise ValueError("Swordsman animation lacks required block arm bones")
        if BLOCK_DONOR_SECONDS > swordsman_animation["clips"][BLOCK_DONOR_CLIP]["duration"]:
            raise ValueError("Swordsman block guard key is beyond its donor clip")
        if any(row[0] in SWORDSMAN_ATTACK_ACTIONS for row in chosen):
            source_names = {row[0] for row in swordsman_animation["bones"]}
            target_names = {row[0] for row in model["bones"]}
            missing = set(SWORDSMAN_ATTACK_BONES) - source_names.intersection(target_names)
            if missing:
                raise ValueError("Swordsman retarget bones missing: " + ", ".join(sorted(missing)))
    if "soldier.spearman.spear_throw_end" not in animation["clips"]:
        raise ValueError("Missing native spear throw recovery")
    scene = setup_scene(args.quality, args.view, args.ortho_scale, args.focus)
    body, rig = setup_body(model, TEAM_PREVIEW[args.team])
    # The donor mesh includes a small disconnected hip scabbard. The authored
    # full arming-sword sheath replaces it in this in-memory review scene.
    props_setup.remove_native_hip_prop(body)
    # The prop helper calibrates rigid offsets at an active Men-at-Arms idle,
    # not at the imported bind pose. Every later sample replaces all 23 bones.
    scene.frame_set(1)
    idle = animation["clips"]["soldier.man_of_arms.attack_idle_01"]
    sample_pose(rig, model, animation, idle, 0.0)
    fit_left_arm_to_guard(rig)
    props = props_setup.setup_props(rig, source_root=ROOT, team_color=TEAM_PREVIEW[args.team])
    if args.quality == "draft":
        # Workbench does not reproduce the PBR/team shaders. Distinct solid
        # colors make socket motion and intersections legible in the draft.
        body.color = (0.82, 0.80, 0.74, 1)
        for key, color in {"spear": (0.43, 0.27, 0.12, 1),
                           "shield": (0.88, 0.88, 0.82, 1),
                           "sword": (0.75, 0.78, 0.80, 1),
                           "sheathed_sword": (0.64, 0.63, 0.57, 1),
                           "sheath": (0.24, 0.13, 0.07, 1)}.items():
            for obj in props[key]:
                if obj.type == "MESH":
                    obj.color = color
    args.output.mkdir(parents=True)
    report = {
        "purpose": "Offline model/attachment motion proof only; no game build or final sprite atlas",
        "modelSha256": sha256(MODEL), "animationSha256": sha256(ANIMATION),
        "swordsmanAnimationSha256": (sha256(SWORDSMAN_ANIMATION)
                                     if swordsman_animation is not None else None),
        "diffuseSha256": sha256(DIFFUSE), "teamMaskSha256": sha256(TEAM_MASK),
        "quality": args.quality, "baseFrameCountPerDonor": args.frames,
        "previewTeam": args.team,
        "previewView": args.view, "previewOrthoScale": args.ortho_scale,
        "previewFocus": args.focus,
        "hideShieldForDiagnostic": args.hide_shield,
        "shieldPolicy": "Open bent guard for leg clearance; fixed left-forearm-local shell/cuff/handle; left fist held on the handle; walk uses 12% native arm swing",
        "limitations": ["Native donor poses with rigid attached props are unapproved candidates.",
                        "The generic stab has 0.45s blended entry and exit, but needs visual approval.",
                        "spear_thrust_native_alt is a short endpoint-matched comparator, not an approved spear motion.",
                        "Lord right-arm draw/sheath retarget is a candidate; scabbard grip fit needs visual approval.",
                        "No spear stow transition or thrown projectile is animated here.",
                        "Draw-sword preview assumes the right hand is empty after spear release; it is not a seamless spear-to-sword action.",
                        "The draw helper's transfer grip is reset before isolated sword attacks; draw-to-attack continuity is unproven.",
                        "The shield and sword block poses are stationary left-arm proofs only; defensive gameplay, hit response, and attack transitions are unimplemented.",
                        "The Swordsman block donor has not yet been adapted to the new bent guard; it is a rejected pose comparator, not an approved shield-block action.",
                        "Other unmodified donor attack and throw poses can likewise overturn the rigid shield; their left-arm poses must be authored before final sprites.",
                        "Swordsman sword-attack comparators transfer bind-corrected upper-body rotations only; MAA root, pelvis, spine, legs, and limb lengths remain native, so donor footwork is omitted.",
                        "Swordsman attack_side_01 and attack_front_01 are candidate swing/stab mappings; weapon path, shield clearance, contact timing, and handoff from draw require visual and in-game approval.",
                        "This review timing does not prove DE runtime animation timing or mechanics."],
        "actions": [],
    }
    report["props"] = props_setup.audit_props(props)
    if any(row[2] in ("draw", "sheathe") for row in chosen):
        report["drawTransitionAudit"] = draw_transition.audit_draw_transition()
    for name, clip_name, mode in chosen:
        is_block = name in BLOCK_ACTIONS
        is_swordsman_attack = name in SWORDSMAN_ATTACK_ACTIONS
        source_animation = swordsman_animation if is_block or is_swordsman_attack else animation
        clip = source_animation["clips"][clip_name]
        # Draw review temporarily recalibrates the drawn sword at the sheath
        # handoff. Restore the original attack grip before any other action.
        draw_transition.reset_draw_transition(props)
        props_setup.set_loadout(props, "sword" if mode in ("draw", "sheathe") else mode)
        directory = args.output / name
        directory.mkdir()
        frames = []
        stab = name in ("spear_thrust", "sword_stab")
        hand_to_socket = None
        right_hand_to_socket = None
        if is_block:
            idle_bases = pose_bases(model, animation, idle, 0.0)
            apply_bases(rig, idle_bases)
            hand_to_socket = (rig.pose.bones["Bip01 L Hand"].matrix.inverted()
                              @ rig.pose.bones["Bip01 Prop2"].matrix)
            guard_bases = swordsman_guard_bases(idle_bases, swordsman_animation)
            duration = BLOCK_RAISE_SECONDS + BLOCK_HOLD_SECONDS + BLOCK_RECOVERY_SECONDS
            sample_times = sorted({round(seconds, 6) for seconds in
                                   (0.0, BLOCK_RAISE_SECONDS,
                                    BLOCK_RAISE_SECONDS + BLOCK_HOLD_SECONDS,
                                    duration,
                                    *(duration * i / (args.frames - 1)
                                      for i in range(args.frames)))})
            timeline = []
            for seconds in sample_times:
                if seconds < BLOCK_RAISE_SECONDS:
                    phase = "block_raise"
                    weight = seconds / BLOCK_RAISE_SECONDS
                elif seconds <= BLOCK_RAISE_SECONDS + BLOCK_HOLD_SECONDS:
                    phase = "block_hold"
                    weight = 1.0
                else:
                    phase = "block_recovery"
                    weight = 1.0 - ((seconds - BLOCK_RAISE_SECONDS - BLOCK_HOLD_SECONDS)
                                    / BLOCK_RECOVERY_SECONDS)
                timeline.append({"seconds": seconds, "phase": phase,
                                 "weight": max(0.0, min(1.0, weight)),
                                 "sourceSeconds": BLOCK_DONOR_SECONDS})
        elif is_swordsman_attack:
            idle_bases = pose_bases(model, animation, idle, 0.0)
            apply_bases(rig, idle_bases)
            hand_to_socket = (rig.pose.bones["Bip01 L Hand"].matrix.inverted()
                              @ rig.pose.bones["Bip01 Prop2"].matrix)
            right_hand_to_socket = (rig.pose.bones["Bip01 R Hand"].matrix.inverted()
                                    @ rig.pose.bones["Bip01 Prop1"].matrix)
            source_idle_bases = pose_bases(swordsman_animation, swordsman_animation,
                                           swordsman_animation["clips"][BLOCK_REFERENCE_IDLE], 0.0)
            first_bases = swordsman_attack_bases(
                idle_bases, source_idle_bases,
                pose_bases(swordsman_animation, swordsman_animation, clip, 0.0))
            last_bases = swordsman_attack_bases(
                idle_bases, source_idle_bases,
                pose_bases(swordsman_animation, swordsman_animation, clip, clip["duration"]))
            timeline = ([{"seconds": SWORDSMAN_ATTACK_ENTRY_SECONDS * j
                          / SWORDSMAN_ATTACK_BLEND_STEPS,
                          "phase": "attack_entry", "weight": j / SWORDSMAN_ATTACK_BLEND_STEPS,
                          "sourceSeconds": 0.0}
                         for j in range(SWORDSMAN_ATTACK_BLEND_STEPS + 1)]
                        + [{"seconds": SWORDSMAN_ATTACK_ENTRY_SECONDS
                            + clip["duration"] * i / (args.frames - 1),
                            "phase": "attack_donor",
                            "sourceSeconds": clip["duration"] * i / (args.frames - 1)}
                           for i in range(1, args.frames)]
                        + [{"seconds": SWORDSMAN_ATTACK_ENTRY_SECONDS + clip["duration"]
                            + SWORDSMAN_ATTACK_RECOVERY_SECONDS * j
                            / SWORDSMAN_ATTACK_BLEND_STEPS,
                            "phase": "attack_recovery", "weight": j / SWORDSMAN_ATTACK_BLEND_STEPS,
                            "sourceSeconds": clip["duration"]}
                           for j in range(1, SWORDSMAN_ATTACK_BLEND_STEPS + 1)])
        elif mode in ("draw", "sheathe"):
            duration = (draw_transition.DRAW_DURATION_SECONDS if mode == "draw"
                        else draw_transition.SHEATHE_DURATION_SECONDS)
            transfer = (draw_transition.DRAW_TRANSFER_FRACTION if mode == "draw"
                        else draw_transition.SHEATHE_TRANSFER_FRACTION)
            fractions = sorted({*(i / (args.frames - 1) for i in range(args.frames)),
                                max(0.0, transfer - 0.015), transfer,
                                min(1.0, transfer + 0.015)})
            timeline = [{"seconds": duration * f, "phase": mode, "fraction": f,
                         "sourceSeconds": duration * f} for f in fractions]
        elif stab:
            idle_bases = pose_bases(model, animation, idle, 0.0)
            first_bases = pose_bases(model, animation, clip, 0.0)
            last_bases = pose_bases(model, animation, clip, clip["duration"])
            timeline = ([{"seconds": STAB_BLEND_SECONDS * j / STAB_BLEND_STEPS,
                          "phase": "anticipation", "weight": j / STAB_BLEND_STEPS} for j in range(STAB_BLEND_STEPS + 1)]
                        + [{"seconds": STAB_BLEND_SECONDS + clip["duration"] * i / (args.frames - 1),
                            "phase": "donor", "sourceSeconds": clip["duration"] * i / (args.frames - 1)}
                           for i in range(1, args.frames)]
                        + [{"seconds": STAB_BLEND_SECONDS + clip["duration"]
                            + STAB_BLEND_SECONDS * j / STAB_BLEND_STEPS,
                            "phase": "recovery", "weight": j / STAB_BLEND_STEPS}
                           for j in range(1, STAB_BLEND_STEPS + 1)])
        elif name == "spear_throw":
            throw_end = animation["clips"]["soldier.spearman.spear_throw_end"]
            throw_last = pose_bases(model, animation, clip, clip["duration"])
            recover_first = pose_bases(model, animation, throw_end, 0.0)
            timeline = ([{"seconds": clip["duration"] * i / (args.frames - 1),
                          "phase": "donor_throw", "sourceSeconds": clip["duration"] * i / (args.frames - 1)}
                         for i in range(args.frames)]
                        + [{"seconds": clip["duration"] + THROW_HANDOFF_SECONDS * j / THROW_HANDOFF_STEPS,
                            "phase": "throw_handoff", "weight": j / THROW_HANDOFF_STEPS}
                           for j in range(1, THROW_HANDOFF_STEPS + 1)]
                        + [{"seconds": clip["duration"] + THROW_HANDOFF_SECONDS
                            + throw_end["duration"] * i / (args.frames - 1),
                            "phase": "donor_recover", "sourceSeconds": throw_end["duration"] * i / (args.frames - 1)}
                           for i in range(1, args.frames)])
        else:
            timeline = [{"seconds": clip["duration"] * i / (args.frames - 1),
                         "phase": "donor", "sourceSeconds": clip["duration"] * i / (args.frames - 1)}
                        for i in range(args.frames)]
        for i, state in enumerate(timeline):
            scene.frame_set(i + 1)
            transition_details = None
            if state["phase"] in ("draw", "sheathe"):
                sample_pose(rig, model, animation, idle, 0.0)
                transition_details = draw_transition.draw_transition_pose(
                    rig, props, state["fraction"], direction=mode)
            elif state["phase"].startswith("block_"):
                blend_pose(rig, idle_bases, guard_bases, state["weight"])
                align_shield_socket_to_hand(rig, hand_to_socket)
            elif is_swordsman_attack:
                if state["phase"] == "attack_entry":
                    blend_pose(rig, idle_bases, first_bases, state["weight"])
                elif state["phase"] == "attack_recovery":
                    blend_pose(rig, last_bases, idle_bases, state["weight"])
                else:
                    donor_bases = pose_bases(swordsman_animation, swordsman_animation,
                                             clip, state["sourceSeconds"])
                    apply_bases(rig, swordsman_attack_bases(
                        idle_bases, source_idle_bases, donor_bases))
                align_shield_socket_to_hand(rig, hand_to_socket)
                align_prop_socket_to_hand(rig, "Bip01 Prop1", "Bip01 R Hand",
                                          right_hand_to_socket)
            elif state["phase"] == "anticipation":
                blend_pose(rig, idle_bases, first_bases, state["weight"])
            elif state["phase"] == "recovery":
                blend_pose(rig, last_bases, idle_bases, state["weight"])
            elif state["phase"] == "throw_handoff":
                blend_pose(rig, throw_last, recover_first, state["weight"])
            elif state["phase"] == "donor_recover":
                sample_pose(rig, model, animation, throw_end, state["sourceSeconds"])
            else:
                sample_pose(rig, model, animation, clip, state["sourceSeconds"])
            if name in GUARD_IDLE_ACTIONS:
                fit_left_arm_to_guard(rig)
            elif name in GUARD_WALK_ACTIONS:
                fit_left_arm_to_guard(rig, GUARD_WALK_NATIVE_SWING)
            if name == "spear_throw":
                # SC2 calls its spear-flight event at 0.56s. Remove the rigid
                # hand prop then; put a fresh spear back once the hand returns.
                replacement_time = timeline[-1]["seconds"] - 0.22
                loadout = ("spear_throw" if state["seconds"] < 0.56 else
                           "throw_release" if state["seconds"] < replacement_time else "spear")
                props_setup.set_loadout(props, loadout)
            props_setup.update_props(props, rig)
            if args.hide_shield:
                for shield_part in props["shield"]:
                    shield_part.hide_render = True
            path = directory / f"frame_{i:03d}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            record = {"seconds": round(state["seconds"], 6), "phase": state["phase"],
                      "sourceSeconds": round(state.get("sourceSeconds", 0.0), 6),
                      "image": str(path.relative_to(args.output)), "sha256": sha256(path)}
            shield_fit = props_setup.audit_shield_fit(props, rig)
            record["shieldFit"] = {
                "minimumForearmCenterlineBehindBack": shield_fit["minimumForearmCenterlineBehindBack"],
                "maximumForearmCenterlineBehindBack": shield_fit["maximumForearmCenterlineBehindBack"],
                "fistClearanceBehindBack": shield_fit["fistClearanceBehindBack"],
                "cuffMountDrift": shield_fit["cuffMountDrift"],
                "fistGripDrift": shield_fit["fistGripDrift"],
                "forwardSafetyShift": shield_fit["forwardSafetyShift"],
                "tiltFromVerticalDegrees": shield_fit["tiltFromVerticalDegrees"],
                "upWorld": shield_fit["upWorld"],
                "faceNormalWorld": shield_fit["faceNormalWorld"],
                "worldHeight": shield_fit["worldHeight"],
            }
            if mode == "sword":
                record["drawnSwordGrip"] = props_setup.audit_drawn_sword_grip(props, rig, body)
            if name in GUARD_IDLE_ACTIONS + GUARD_WALK_ACTIONS:
                record["leftArmGuard"] = left_arm_guard_audit(rig)
            if name in GUARD_WALK_ACTIONS:
                record["shieldLegClearance"] = shield_leg_clearance_audit(body, props)
            if transition_details is not None:
                record["transition"] = transition_details
            frames.append(record)
        report["actions"].append({"name": name, "donorClip": clip_name,
                                  "donorSource": (str(SWORDSMAN_ANIMATION.relative_to(ROOT))
                                                  if is_block or is_swordsman_attack else
                                                  str(ANIMATION.relative_to(ROOT))),
                                  "referenceIdleClip": (BLOCK_REFERENCE_IDLE
                                                        if is_block or is_swordsman_attack else None),
                                  "donorGuardSampleSeconds": BLOCK_DONOR_SECONDS if is_block else None,
                                  "authoredGuardNativeSwing": (0.0 if name in GUARD_IDLE_ACTIONS else
                                                                GUARD_WALK_NATIVE_SWING
                                                                if name in GUARD_WALK_ACTIONS else None),
                                  "retargetedBones": (list(BLOCK_BONES) if is_block else
                                                      list(SWORDSMAN_ATTACK_BONES)
                                                      if is_swordsman_attack else None),
                                  "prop2Alignment": ("Preserve idle hand-to-Prop2 grip transform every frame"
                                                     if is_block or is_swordsman_attack else None),
                                  "prop1Alignment": ("Preserve idle hand-to-Prop1 sword grip transform every frame"
                                                     if is_swordsman_attack else None),
                                  "rootDisplacementSuppressed": is_block or is_swordsman_attack,
                                  "blockPhaseSeconds": ({"raise": BLOCK_RAISE_SECONDS,
                                                         "hold": BLOCK_HOLD_SECONDS,
                                                         "recovery": BLOCK_RECOVERY_SECONDS}
                                                        if is_block else None),
                                  "swordsmanAttackPhaseSeconds": ({
                                      "entry": SWORDSMAN_ATTACK_ENTRY_SECONDS,
                                      "donor": clip["duration"],
                                      "recovery": SWORDSMAN_ATTACK_RECOVERY_SECONDS,
                                  } if is_swordsman_attack else None),
                                  "secondDonorClip": (
                                      "soldier.spearman.spear_throw_end" if name == "spear_throw" else
                                      draw_transition.DRAW_CLIP if mode == "draw" else
                                      draw_transition.SHEATHE_CLIP if mode == "sheathe" else None),
                                  "loadout": mode,
                                  "precondition": ("Right hand already empty after spear release; spear stow/rearm is unresolved"
                                                   if mode == "draw" else None),
                                  "durationSeconds": timeline[-1]["seconds"],
                                  "donorDurationSeconds": clip["duration"],
                                  "transitionSeconds": (SWORDSMAN_ATTACK_ENTRY_SECONDS
                                                        + SWORDSMAN_ATTACK_RECOVERY_SECONDS
                                                        if is_swordsman_attack else
                                                        STAB_BLEND_SECONDS if stab else 0),
                                  "throwHandoffSeconds": THROW_HANDOFF_SECONDS if name == "spear_throw" else 0,
                                  "spearReleaseSeconds": 0.56 if name == "spear_throw" else None,
                                  "gripGapAtTransferUnits": (frames[0]["transition"]["gripGapAtTransferUnits"]
                                                             if mode in ("draw", "sheathe") else None),
                                  "needsSheathRefit": (frames[0]["transition"]["needsSheathRefit"]
                                                     if mode in ("draw", "sheathe") else None),
                                  "frameCount": len(frames),
                                  "frames": frames})
        draw_transition.reset_draw_transition(props)
    (args.output / "manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("MAA_ACTION_PROOF", json.dumps({"manifest": str(args.output / "manifest.json"),
                                          "actions": [a["name"] for a in report["actions"]]}))


if __name__ == "__main__":
    main()
