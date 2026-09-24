"""UNIT-05j/05s/ART-15: full Hobilar rebake v3 (new attack, relight, shaded pennant).

Renders raw colour/mask/shadow for ONE donor clip of the exact 944-key Knight target
into output/sh2-hobilar/rebake-v3-*/raw, against the frozen v2 job/plan:

* lc_idle_1 / lc_walk / lc_canter: the APPROVED UNIT-05l carry geometry, step for step
  (installed shield + spear mounts, 62 deg carry about the grip, 0.8.14 wood-edge pennant
  root, horse-rear roll, 0.65 scale, 0.3 drape). Geometry must stay identical; the
  compact shadow triangles are asserted equal to the frozen v2 ones.
* lc_death: the frozen v2 death recipe (installed mounts, Z60 clearance, donor pennant
  hang 0.25). Geometry identical to v2.
* attack keys (the plan's lc_stationary_attack slots): UNIT-05j. Rider clip
  lc_stationary_attack with the spear in its SH2-native frame (lance-local == `Bip01 Prop1`,
  grip at the bone tail like the installed mount). With the native frame the donor clip is
  a real downward-forward spear thrust that starts and ends upright; the frozen v2 aimed
  mount (tip along -Prop1 Y) turned it into a backward swing. Native phase p (0..17) plays
  donor fraction clamp((p-1)/15); rider pose blends from/to the lc_idle_1 frame-0 pose
  (weights 1, .6, .25 at p0,1,2 and p17,16,15) and the spear matrix blends to the approved
  carry, so p0 and p17 equal the idle carry. The horse holds its idle frame 0 throughout.
  The pennant uses the carry rule (rear roll, drape) on the attack flag clip.

Lighting: optional --lighting JSON (from LIGHTING.md) moves/re-powers the key and fill;
default is the frozen v2 rig. Pennant: --pennant-style v2 (flat white 0.92, flat faces)
or cloth (lower albedo, smooth-shaded normals; silhouette unchanged).
Nothing is packed or installed here.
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
from mathutils import Matrix, Quaternion, Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hobilar_scene", ROOT / "scripts/hobilar_scene.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)
carry, idle, target, base, proof, sample, motion, art = (hs.carry, hs.idle, hs.target, hs.base,
                                                         hs.proof, hs.sample, hs.motion, hs.art)
from hobilar_flag_mount import FlagRegistration  # noqa: E402

SCHEMA = "hobilar-rebake-v3-raw-v1"
CLIPS = ("lc_idle_1", "lc_walk", "lc_canter", "lc_stationary_attack", "lc_death")
ATTACK_RIDER_CLIP = "lc_stationary_attack"
POSE_BLEND = {0: 1.0, 1: 0.6, 2: 0.25, 15: 0.25, 16: 0.6, 17: 1.0}
SPEAR_EL_BLEND = (30.0, 75.0)  # donor elevation band where the spear eases into the carry
PROOF_ATTACK_PHASES = tuple(range(18))
PROOF_DIRECTIONS = (6, 7, 1, 3)


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--action", choices=CLIPS, required=True)
    parser.add_argument("--mode", choices=("proof", "full"), required=True)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--keys", default="")
    parser.add_argument("--lighting", type=Path, default=None)
    parser.add_argument("--pennant-style", choices=("v2", "cloth"), default="cloth")
    parser.add_argument("--pennant-albedo", type=float, default=0.72)
    parser.add_argument("--attack-retarget", choices=("none", "level-gaze"), default="none",
                        help="v4 (UNIT-05j): level the thrust at horse-head height and lift the gaze")
    parser.add_argument("--shield", choices=("installed", "native"), default="installed",
                        help="v4 (UNIT-05r): native = shield-local == Bip01 L Forearm frame")
    parser.add_argument("--shield-offset", type=float, default=0.0,
                        help="Outward offset (donor units) along the shield normal, native mode")
    parser.add_argument("--attack-variant", choices=("both", "A", "B"), default="both",
                        help="v5: A = underhand on the even attack block (576-719), B = overhand on "
                             "the odd block (1296-1439, key suffix -B); both = one art for both")
    parser.add_argument("--attack-mode", choices=("donor", "procedural"), default="donor",
                        help="v5 (UNIT-05j): procedural spear-driven thrust with arm IK")
    parser.add_argument("--closeup-phases", default="",
                        help="Attack phases that also get 4x head/gaze close-ups (e.g. 5,7)")
    return parser.parse_args(argv)


# ---------------------------------------------------------------- lighting / pennant

def apply_lighting(spec_path: Path | None) -> dict:
    lights = {name: bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")}
    report = {name: {"location": list(obj.location), "energy": obj.data.energy, "size": obj.data.size}
              for name, obj in lights.items()}
    if spec_path is None:
        return {"source": "frozen v2 rig", "lights": report}
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    aim = Vector(spec.get("aim", (0, 0, 180)))
    for name, obj in lights.items():
        entry = spec.get({"HobilarKey": "key", "HobilarFill": "fill"}[name])
        if not entry:
            continue
        if "location" in entry:
            obj.location = Vector(entry["location"])
        if "energy" in entry:
            obj.data.energy = float(entry["energy"])
        if "size" in entry:
            obj.data.size = float(entry["size"])
        obj.rotation_euler = (aim - obj.location).to_track_quat("-Z", "Y").to_euler()
    if "worldStrength" in spec:
        bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = \
            float(spec["worldStrength"])
    bpy.context.view_layer.update()
    return {"source": str(spec_path), "spec": spec,
            "lights": {name: {"location": list(obj.location), "energy": obj.data.energy,
                              "size": obj.data.size} for name, obj in lights.items()}}


FOLDS = 2.5          # fold ridges along the pennant length (root -> tail)
FOLD_BUMP = 1.0      # bump strength; shading only, silhouette unchanged
FOLD_DEPTH = 5.0     # donor units of apparent fold depth (Bump Distance)


def pennant_uv_axis(obj) -> tuple[Vector, Vector]:
    """UV of the root edge midpoint and the unit UV vector root -> free tail (donor
    vertex ids 0/4 root, 1/3 tail, as in bake_draped_flag)."""
    uv = obj.data.uv_layers.active.data
    by_vertex = {}
    for loop in obj.data.loops:
        by_vertex.setdefault(loop.vertex_index, Vector(uv[loop.index].uv))
    root = (by_vertex[0] + by_vertex[4]) / 2
    tail = (by_vertex[1] + by_vertex[3]) / 2
    return root, (tail - root)


def cloth_material(albedo: float, uv_root: Vector, uv_axis: Vector) -> bpy.types.Material:
    """UNIT-05s: matte linen instead of the flat 0.92 white that clipped to 255.

    Base colour `albedo`, roughness 0.9, smooth-shaded normals, plus fold ridges as a
    bump (sin of the UV distance along root->tail): shading varies across the cloth like
    wind folds without moving a single vertex, so alpha/silhouette and mask stay exact."""
    material = bpy.data.materials.new("HobilarV3ClothPennant")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (albedo, albedo * 0.99, albedo * 0.955, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    coords = nodes.new("ShaderNodeTexCoord")
    offset = nodes.new("ShaderNodeVectorMath")
    offset.operation = "SUBTRACT"
    offset.inputs[1].default_value = (uv_root.x, uv_root.y, 0)
    along = nodes.new("ShaderNodeVectorMath")
    along.operation = "DOT_PRODUCT"
    length_sq = max(uv_axis.length_squared, 1e-8)
    along.inputs[1].default_value = (uv_axis.x / length_sq, uv_axis.y / length_sq, 0)
    phase = nodes.new("ShaderNodeMath")
    phase.operation = "MULTIPLY"
    phase.inputs[1].default_value = 2 * math.pi * FOLDS
    wave = nodes.new("ShaderNodeMath")
    wave.operation = "SINE"
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = FOLD_BUMP
    bump.inputs["Distance"].default_value = FOLD_DEPTH
    links.new(coords.outputs["UV"], offset.inputs[0])
    links.new(offset.outputs["Vector"], along.inputs[0])
    links.new(along.outputs["Value"], phase.inputs[0])
    links.new(phase.outputs["Value"], wave.inputs[0])
    links.new(wave.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


_CLOTH = {}


def style_pennant(objects, style: str, albedo: float) -> None:
    if style == "v2":
        return
    for obj in objects:
        if obj.type != "MESH":
            continue
        if "material" not in _CLOTH:
            root, axis = pennant_uv_axis(obj)
            _CLOTH["material"] = cloth_material(albedo, root, axis)
            _CLOTH["uv"] = [list(root), list(axis)]
        obj.data.materials.clear()
        obj.data.materials.append(_CLOTH["material"])
        for polygon in obj.data.polygons:
            polygon.material_index = 0
            polygon.use_smooth = True


# ---------------------------------------------------------------- attack helpers

def pose_snapshot(rig) -> dict:
    return {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy())
            for pb in rig.pose.bones}


def apply_pose(rig, pose: dict) -> None:
    for pb in rig.pose.bones:
        loc, rot, scl = pose[pb.name]
        pb.location, pb.rotation_quaternion, pb.scale = loc.copy(), rot.copy(), scl.copy()


def set_tracks_muted(rigs, muted: bool) -> None:
    for rig in rigs:
        for track in rig.animation_data.nla_tracks:
            track.mute = muted
    if not muted:
        bpy.context.view_layer.update()


def blend_pose(rig, reference: dict, weight: float) -> None:
    if weight <= 0:
        return
    for pb in rig.pose.bones:
        if pb.rotation_mode != "QUATERNION":
            raise RuntimeError(f"Unexpected rotation mode on {pb.name}: {pb.rotation_mode}")
        loc, rot, scl = reference[pb.name]
        pb.location = pb.location.lerp(loc, weight)
        pb.rotation_quaternion = pb.rotation_quaternion.slerp(rot, weight)
        pb.scale = pb.scale.lerp(scl, weight)
    bpy.context.view_layer.update()


def native_lance_matrix(scene) -> Matrix:
    """SH2-native spear frame: lance-local == Bip01 Prop1 rotation, grip at the bone tail
    (where the installed bone-parented mount also puts the grip)."""
    bone = scene.rig.pose.bones["Bip01 Prop1"]
    world = scene.rig.matrix_world @ bone.matrix
    tail = scene.rig.matrix_world @ bone.tail
    rotation = world.to_3x3().normalized().to_4x4()
    return Matrix.Translation(tail) @ rotation


def blend_matrices(a: Matrix, b: Matrix, t: float) -> Matrix:
    qa, qb = a.to_quaternion(), b.to_quaternion()
    q = qa.slerp(qb, t)
    loc = a.translation.lerp(b.translation, t)
    return Matrix.Translation(loc) @ q.to_matrix().to_4x4()


GAZE_BONES = {"Bip01 Spine": 0.5, "Bip01 Spine1": 0.8, "Bip01 Spine2": 0.8,
              "Bip01 Neck": 0.9, "Bip01 Head": 1.0}
LEVEL_CLAMP = (-20.0, 0.0)
FOREARM_SHARE = 0.5
TIP_LENGTH = 286.79254


def rotate_bone_world(rig, name: str, rotation: Quaternion) -> None:
    """Rotate one pose bone by a WORLD rotation about its own head (children follow)."""
    pb = rig.pose.bones[name]
    world = rig.matrix_world @ pb.matrix
    head = world.translation.copy()
    new = Matrix.Translation(head) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-head) @ world
    pb.matrix = rig.matrix_world.inverted() @ new
    bpy.context.view_layer.update()


def blend_bones(rig, reference: dict, weights: dict) -> None:
    for name, weight in weights.items():
        pb = rig.pose.bones.get(name)
        if pb is None or weight <= 0:
            continue
        pb.rotation_quaternion = pb.rotation_quaternion.slerp(reference[name][1], weight)
    bpy.context.view_layer.update()


def horse_head_z(horse_rig) -> float:
    heads = [b for b in horse_rig.pose.bones if "head" in b.name.lower()]
    return sum((horse_rig.matrix_world @ b.head).z for b in heads) / len(heads)


def place_native_shield(scene, offset: float) -> dict:
    """UNIT-05r: SH2-native shield frame (shield-local == Bip01 L Forearm), pushed `offset`
    along its own outward normal (local thin axis, sign away from the chest)."""
    world = scene.bone_world("Bip01 L Forearm")
    local = [v.co for v in scene.shield_mesh.data.vertices]
    ext = [max(q[i] for q in local) - min(q[i] for q in local) for i in range(3)]
    thin = ext.index(min(ext))
    axis = Vector([1.0 if i == thin else 0.0 for i in range(3)])
    centre_world = world @ (sum(local, Vector()) / len(local))
    chest = scene.bone_head("Bip01 Spine1")
    normal_world = (world.to_3x3() @ axis).normalized()
    sign = 1.0 if normal_world.dot(centre_world - chest) > 0 else -1.0
    scene.shield_mesh.matrix_world = world @ Matrix.Translation(axis * sign * offset)
    bpy.context.view_layer.update()
    return {"mode": "native", "offset": offset, "thinLocalAxis": "XYZ"[thin], "sign": sign}


# ---------------------------------------------------------------- v5 procedural attack
# Native Knight lance attack (body_knight-1296..1439): upright, lower, level wind-back, thrust,
# back up; twice in 18 phases (peaks p6-7 and p15-16). Keys per native phase:
# (b = blend carry -> level, s = travel along the spear axis in donor units; + = forward).
# Two strikes per 18 native phases, like the native Knight lance attack (peaks p6-7, p15-16).
# (b, s): b = raise/lower blend carry -> strike frame; s = travel along the strike line
# (donor units, + forward). While b == 1 the spear ONLY slides along its own axis, so the tip
# stays on one straight line to one target point; raising/lowering happens only when b < 1.
ATTACK_KEYS = [(0.0, 0), (0.333, 0), (0.5, 0), (0.667, 0), (1.0, -10), (1.0, -20), (1.0, 8),
               (1.0, 28), (1.0, 12), (0.7, 0), (1.0, -18), (1.0, 10), (1.0, 28), (1.0, 12),
               (0.667, 0), (0.5, 0), (0.333, 0), (0.0, 0)]
PEAK_PHASES = (7, 12)
PEAK_TRAVEL = 28.0
TRAVEL_RANGE = (-20.0, 28.0)
SPEAR_LENGTH = 286.79254
# Grip offset of the strike frame from the carry grip (model units; -Y = horse front).
VARIANT_GRIP_Z = {"A": 12.0,   # underhand: grip at the hip, driven forward and slightly up
                  "B": 78.0}   # overhand: grip raised above the shoulder
VARIANT_HAND_ROLL = {"A": 0.0, "B": 180.0}         # hand re-grips around the (roll-locked) shaft


def ease(b: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, b)))


def spear_axis(matrix: Matrix) -> Vector:
    return (matrix.to_3x3() @ Vector((0, 0, 1))).normalized()


def spear_roll_reference(matrix: Matrix) -> float:
    """Roll of the spear's local X about its own axis, measured against the vertical plane
    through the axis (0 = X lies in that plane)."""
    axis = spear_axis(matrix)
    x = (matrix.to_3x3() @ Vector((1, 0, 0))).normalized()
    lateral = axis.cross(Vector((0, 0, 1)))
    if lateral.length < 1e-6:
        return 0.0
    lateral.normalize()
    up_in_plane = lateral.cross(axis)
    return math.degrees(math.atan2(x.dot(lateral), x.dot(up_in_plane)))


def strike_direction(grip: Vector, target_z: float) -> Vector:
    """Straight ahead of the horse (-Y), pitched so the tip at peak travel is at target_z."""
    s = max(-0.6, min(0.6, (target_z - grip.z) / (SPEAR_LENGTH + PEAK_TRAVEL)))
    return Vector((0.0, -math.sqrt(1 - s * s), s))


def procedural_spear(carry_matrix: Matrix, strike_grip: Vector, strike_dir: Vector,
                     blend: float, travel: float) -> Matrix:
    """Roll-locked spear: the carry frame turned by the minimal rotation from the carry axis
    to an axis interpolated (eased elevation/azimuth) toward the strike axis; grip interpolated
    carry -> strike grip, then slid `travel` along its own axis."""
    b = ease(blend)
    d0 = spear_axis(carry_matrix)
    el0, az0 = math.asin(d0.z), math.atan2(d0.x, -d0.y)
    el1, az1 = math.asin(strike_dir.z), math.atan2(strike_dir.x, -strike_dir.y)
    el, az = el0 + (el1 - el0) * b, az0 + (az1 - az0) * b
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    if blend >= 1.0:
        d = strike_dir.copy()
    rot = d0.rotation_difference(d).to_matrix().to_4x4()
    frame = rot @ carry_matrix.to_3x3().normalized().to_4x4()
    grip = carry_matrix.translation.lerp(strike_grip, b)
    return Matrix.Translation(grip + d * travel) @ frame


def forearm_twist_to(rig, hand_target_q: Quaternion, wrist_rel: Quaternion) -> None:
    """Take the twist (about the forearm axis) the wrist would need, and give it to the forearm."""
    fore = rig.matrix_world @ rig.pose.bones["Bip01 R Forearm"].matrix
    need = hand_target_q @ wrist_rel.inverted()
    q = need @ fore.to_quaternion().inverted()
    axis = (rig.matrix_world @ rig.pose.bones["Bip01 R Hand"].head -
            rig.matrix_world @ rig.pose.bones["Bip01 R Forearm"].head).normalized()
    proj = Vector((q.x, q.y, q.z)).dot(axis)
    twist = Quaternion((q.w, axis.x * proj, axis.y * proj, axis.z * proj))
    if twist.magnitude < 1e-8:
        return
    twist.normalize()
    rotate_bone_world(rig, "Bip01 R Forearm", twist)


def two_bone_ik(rig, target: Vector, pole: Vector) -> None:
    """Analytic right-arm IK: move the wrist (Bip01 R Hand head) onto `target`, elbow bent toward `pole`."""
    bones = rig.pose.bones
    head = lambda n: rig.matrix_world @ bones[n].head
    s, e, w = head("Bip01 R UpperArm"), head("Bip01 R Forearm"), head("Bip01 R Hand")
    a, b = (e - s).length, (w - e).length
    d = target - s
    length = min(d.length, (a + b) * 0.999)
    dn = d.normalized()
    x = (a * a - b * b + length * length) / (2 * length)
    h = math.sqrt(max(a * a - x * x, 0.0))
    pp = pole - dn * pole.dot(dn)
    pp = pp.normalized() if pp.length > 1e-6 else Vector((1, 0, 0))
    elbow = s + dn * x + pp * h
    rotate_bone_world(rig, "Bip01 R UpperArm", (e - s).rotation_difference(elbow - s))
    e1, w1 = head("Bip01 R Forearm"), head("Bip01 R Hand")
    rotate_bone_world(rig, "Bip01 R Forearm", (w1 - e1).rotation_difference(s + dn * length - e1))


def wrist_bend(rig, reference_rel: Quaternion) -> float:
    fore = (rig.matrix_world @ rig.pose.bones["Bip01 R Forearm"].matrix).to_quaternion()
    hand = (rig.matrix_world @ rig.pose.bones["Bip01 R Hand"].matrix).to_quaternion()
    return math.degrees((fore.inverted() @ hand).rotation_difference(reference_rel).angle)


def elevation(matrix: Matrix) -> float:
    d = (matrix.to_3x3() @ Vector((0, 0, 1))).normalized()
    return math.degrees(math.asin(max(-1, min(1, d.z))))


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- pennant (carry rule)

def carry_pennant(scene, registration, rear: Vector, drape: float, enforce_rear: bool) -> dict:
    job = scene.job
    pennant = registration.align_current_frame(rotate_trailing=False)
    if pennant["rootError"] > 0.05:
        raise RuntimeError("Detached pennant")
    edge_alignment = idle.align_flag_edge(registration, scene.flag, carry.FLAG_SIDE)
    wind = carry.roll_flag_rear(registration, scene.flag, rear, 0.0)
    root = registration.lance_mesh.matrix_world @ registration.anchor_local
    scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ \
        Matrix.Translation(-root)
    for obj in scene.flag:
        obj.matrix_world = scale @ obj.matrix_world
    bpy.context.view_layer.update()
    placed_root, _ = registration._flag_root_tip()
    root_error = (placed_root - root).length
    if root_error > 0.05:
        raise RuntimeError("Scaled pennant detached")
    edge_contact = idle.edge_contact_after_scale(registration, side=carry.FLAG_SIDE)
    baked, drape_report = idle.bake_draped_flag(registration, drape, carry.FLAG_SIDE)
    rider_bvh = carry.evaluated_bvh(scene.rider)
    if enforce_rear:
        rearward = carry.rear_metric(baked, rear, rider_bvh, registration)
    else:
        try:
            rearward = carry.rear_metric(baked, rear, rider_bvh, registration)
            rearward["rearEnforced"] = False
        except RuntimeError as error:  # level spear: cloth hangs under the shaft
            points = [baked.matrix_world @ v.co for v in baked.data.vertices]
            root_pt, tip_pt = (points[0] + points[4]) / 2, (points[1] + points[3]) / 2
            rearward = {"rearEnforced": False, "note": str(error), "root": list(root_pt),
                        "freeTip": list(tip_pt), "rearProjection": (tip_pt - root_pt).dot(rear),
                        "minClothToRiderDistance": min(rider_bvh.find_nearest(p)[3] for p in points)}
    return {"baked": baked, "pennant": pennant, "edgeAlignment": edge_alignment, "wind": wind,
            "rootError": root_error, "edgeContact": edge_contact, "drape": drape_report,
            "rearward": rearward}


# ---------------------------------------------------------------- main

def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    if not out.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) or \
            not out.name.startswith(("rebake-v3-", "rebake-v4-", "rebake-v5-")):
        raise ValueError("Use an output/sh2-hobilar/rebake-v3-*/rebake-v4-* directory")
    if opt.mode == "full" and opt.samples != 64:
        raise ValueError("Full rebake is pinned to 64 Cycles samples")
    manifest_path = out / f"manifest-{opt.action}.json"
    if manifest_path.exists():
        raise FileExistsError(manifest_path)
    if base.game_running():
        raise RuntimeError("SHCDE is running")
    job, plan, actions = hs.frozen_sources()
    groups_by_key: dict[str, list[dict]] = {}
    for record in plan["records"]:
        if record["donorClip"] == opt.action:
            groups_by_key.setdefault(record["renderKey"], []).append(record)
    requested = {k.strip() for k in opt.keys.split(",") if k.strip()}
    selected = []
    for key, group in sorted(groups_by_key.items()):
        record = group[0]
        fraction = target.exact_fraction(record)
        if opt.mode == "full" or (key in requested if requested else
                                  (record["donorDirection"] in PROOF_DIRECTIONS and
                                   (opt.action != "lc_stationary_attack" or True) and
                                   (opt.action == "lc_stationary_attack" or
                                    fraction in (Fraction(0), Fraction(1, 2))))):
            selected.append((key, record, fraction))
    is_attack = opt.action == "lc_stationary_attack"
    scene_clip = ATTACK_RIDER_CLIP if is_attack else opt.action
    # The attack pennant uses the idle flag clip: same rest mesh as the carry cloth and the
    # idle flutter at phase/17, so p0/p17 match the idle carry's cloth.
    scene = hs.HobilarScene(scene_clip, opt.samples, flag_clip="lc_idle_1" if is_attack else None)
    lighting = apply_lighting(opt.lighting)
    scene.bases = {obj.name: obj.matrix_world.copy() for obj in [scene.camera] + scene.lights}
    reference_pose = None
    if is_attack:
        # Horse: hold lc_idle_1's horse at its frame 0 (the idle carry's own horse pose).
        idle_files = plan["donorFiles"]["lc_idle_1"]
        horse_idle = motion.import_gr2(Path(plan["geometry"]["horse"]["path"]),
                                       Path(idle_files["horse"]["path"]))
        idle_horse_rig = motion.rig_of(horse_idle, "horse-idle")
        sample.assign_action(idle_horse_rig)
        rider_idle = motion.import_gr2(Path(plan["geometry"]["rider"]["path"]),
                                       Path(idle_files["rider"]["path"]))
        idle_rig = motion.rig_of(rider_idle, "rider-idle")
        sample.assign_action(idle_rig, repeats=2)
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        reference_pose = pose_snapshot(idle_rig)
        horse_reference = pose_snapshot(idle_horse_rig)
        for obj in rider_idle + horse_idle:
            obj.hide_render = True
            obj.hide_viewport = True
        # Swap the scene horse's animation for the frozen idle frame-0 pose each phase.
        scene.horse_reference = horse_reference
        flag_rig = motion.rig_of(scene.flag, "flag")
        flag_poses = {}
        for phase in range(18):
            scene.set_phase(Fraction(phase, 17))
            flag_poses[phase] = pose_snapshot(flag_rig)
        attack_rigs = (scene.rig, scene.horse_rig, flag_rig)
        # The frozen mounts are defined at the clip's frame-1 pose; the idle carry's were made
        # at the idle frame-1 pose. Remount at that pose so p0/p17 match the idle carry.
        set_tracks_muted(attack_rigs, True)
        apply_pose(scene.rig, reference_pose)
        bpy.context.view_layer.update()
        scene.remount_installed()
        set_tracks_muted(attack_rigs, False)
    shield_info = {"mode": "installed"}
    if opt.shield == "native":
        if is_attack:
            set_tracks_muted(attack_rigs, True)
            apply_pose(scene.rig, reference_pose)
        else:
            bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        # Bone-parented: setting the world matrix once fixes the bone-space relation for all frames.
        shield_info = place_native_shield(scene, opt.shield_offset)
        if is_attack:
            set_tracks_muted(attack_rigs, False)
    closeup_phases = {int(v) for v in opt.closeup_phases.split(",") if v.strip()}
    procedural = None
    if is_attack and opt.attack_mode == "procedural":
        set_tracks_muted(attack_rigs, True)
        apply_pose(scene.rig, reference_pose)
        apply_pose(scene.horse_rig, scene.horse_reference)
        bpy.context.view_layer.update()
        carry.set_carry(scene.lance)
        carry_matrix = scene.lance_mesh.matrix_world.copy()
        hand_ref = scene.bone_world("Bip01 R Hand")
        fore_ref = scene.bone_world("Bip01 R Forearm")
        elbow_ref = scene.bone_head("Bip01 R Forearm")
        shoulder_ref = scene.bone_head("Bip01 R UpperArm")
        wrist_ref = scene.bone_head("Bip01 R Hand")
        sw = (wrist_ref - shoulder_ref).normalized()
        pole_ref = (elbow_ref - shoulder_ref) - sw * (elbow_ref - shoulder_ref).dot(sw)
        procedural = {"carry": carry_matrix, "grip": carry_matrix.translation.copy(),
                      "rel": hand_ref.inverted() @ carry_matrix,
                      "wristRel": fore_ref.to_quaternion().inverted() @ hand_ref.to_quaternion(),
                      "pole": pole_ref.normalized(), "roll0": spear_roll_reference(carry_matrix),
                      "horseHeadZ": horse_head_z(scene.horse_rig)}
        horse_mesh = next(o for o in scene.horse if o.type == "MESH")
        hv = scene.evaluated_vertices(horse_mesh)
        front = min(v.y for v in hv)
        head_top = max(v.z for v in hv if v.y < front + 45)
        variant = opt.attack_variant if opt.attack_variant != "both" else "A"
        shoulder = scene.bone_head("Bip01 R UpperArm")
        reach = ((scene.bone_head("Bip01 R Forearm") - shoulder).length +
                 (scene.bone_head("Bip01 R Hand") - scene.bone_head("Bip01 R Forearm")).length)
        nominal_roll = Matrix.Rotation(math.radians(VARIANT_HAND_ROLL[variant]), 4, "Z")
        best_grip = None
        for dy in range(-40, 41, 2):
            grip_c = procedural["grip"] + Vector((0.0, float(dy), VARIANT_GRIP_Z[variant]))
            dir_c = strike_direction(grip_c, head_top)
            worst = 0.0
            for s in (TRAVEL_RANGE[0], 0.0, TRAVEL_RANGE[1]):
                frame = procedural_spear(procedural["carry"], grip_c, dir_c, 1.0, s)
                wrist = (frame @ nominal_roll @ procedural["rel"].inverted()).translation
                worst = max(worst, (wrist - shoulder).length)
            if best_grip is None or worst < best_grip[0]:
                best_grip = (worst, grip_c, dir_c)
        if best_grip[0] > 0.97 * reach:
            raise RuntimeError(f"Strike line out of arm reach: {best_grip[0]} > {reach}")
        strike_grip, strike_dir = best_grip[1], best_grip[2]
        procedural.update({"variant": variant, "horseHeadTopZ": head_top, "targetZ": head_top,
                           "strikeGrip": strike_grip, "strikeDir": strike_dir,
                           "strikeLineOrigin": strike_grip + strike_dir * SPEAR_LENGTH,
                           "handRoll": VARIANT_HAND_ROLL[variant], "armReach": reach,
                           "worstWristToShoulder": best_grip[0]})
        # Arm solutions per phase (camera independent), chosen in phase order with continuity.
        arm_cache, prev_roll = {}, 0.0
        base_pole = procedural["pole"]
        poles = [base_pole] + [Quaternion(Vector((0, 0, 1)), math.radians(a)) @ base_pole
                               for a in (-60, -40, -20, 20, 40, 60)] + [
            Vector((0.2, 0.3, -1)).normalized(), Vector((-1, 0.2, -0.6)).normalized(),
            Vector((-1, 0.4, 0.3)).normalized()]
        for ph, (blend_k, travel_k) in enumerate(ATTACK_KEYS):
            apply_pose(scene.rig, reference_pose)
            bpy.context.view_layer.update()
            if blend_k == 0 and travel_k == 0:
                arm_cache[ph] = {"pose": pose_snapshot(scene.rig), "roll": 0.0, "bend": 0.0,
                                 "pole": None, "error": 0.0}
                prev_roll = 0.0
                continue
            spear_k = procedural_spear(procedural["carry"], strike_grip, strike_dir, blend_k, travel_k)
            nominal = VARIANT_HAND_ROLL[variant] * ease(blend_k)
            best = None
            for droll in range(-30, 31, 10):
                roll_deg = nominal + droll
                hand_t = spear_k @ Matrix.Rotation(math.radians(roll_deg), 4, "Z") @ procedural["rel"].inverted()
                for pole in poles:
                    apply_pose(scene.rig, reference_pose)
                    bpy.context.view_layer.update()
                    two_bone_ik(scene.rig, hand_t.translation, pole)
                    forearm_twist_to(scene.rig, hand_t.to_quaternion(), procedural["wristRel"])
                    cur = scene.bone_world("Bip01 R Hand")
                    rotate_bone_world(scene.rig, "Bip01 R Hand",
                                      hand_t.to_quaternion() @ cur.to_quaternion().inverted())
                    bend = wrist_bend(scene.rig, procedural["wristRel"])
                    err = (scene.bone_world("Bip01 R Hand").translation - hand_t.translation).length
                    score = (bend + 3 * err + 0.5 * abs(roll_deg - prev_roll) +
                             6 * math.degrees(pole.angle(base_pole)) / 60)
                    if best is None or score < best[0]:
                        best = (score, roll_deg, pole, bend, err, pose_snapshot(scene.rig))
            _, roll_deg, pole, bend, err, pose = best
            arm_cache[ph] = {"pose": pose, "roll": roll_deg, "bend": bend, "pole": list(pole), "error": err}
            prev_roll = roll_deg
        procedural["arm"] = arm_cache
        set_tracks_muted(attack_rigs, False)
    registration = FlagRegistration(scene.flag, scene.lance,
                                    anchor_local=(idle.shaft_edge_anchor(scene.lance, carry.FLAG_SIDE)
                                                  if opt.action != "lc_death" else
                                                  Vector(job["settings"]["flagAnchorLanceLocal"])))
    art.set_white_flag(scene.flag)
    style_pennant(scene.flag, opt.pennant_style, opt.pennant_albedo)
    beauty = base.snapshot_materials(scene.groups)
    cross = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_mask_materials(scene.groups, cross)
    target.apply_shield_material_policy(scene.groups, job, "mask")
    art.select_flag_cross(scene.flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
    masks = base.snapshot_materials(scene.groups)
    bscene = bpy.context.scene
    size = plan["camera"]["canvasPixels"]
    raw = out / "raw"
    for child in ("color", "mask", "shadow", "meta"):
        (raw / child).mkdir(parents=True, exist_ok=True)
    frozen_raw = idle.JOB.parent / "raw"
    rows = []
    variant_block = {"A": "attack_even", "B": "attack_odd"}.get(opt.attack_variant)
    for base_key, record, fraction in selected:
        key = base_key + ("-B" if is_attack and opt.attack_variant == "B" else "")
        aliases = [item["sprite"] for item in groups_by_key[base_key]
                   if not is_attack or variant_block is None or item["nativeBlock"] == variant_block]
        meta_path = raw / "meta" / f"{key}.json"
        if carry.complete(meta_path, raw, key) or (meta_path.is_file() and
                                                   json.loads(meta_path.read_text())["schema"] == SCHEMA and
                                                   all((raw / v["file"]).is_file() for v in
                                                       json.loads(meta_path.read_text())["outputs"].values())):
            rows.append(json.loads(meta_path.read_text(encoding="utf-8")))
            continue
        if base.game_running():
            raise RuntimeError("SHCDE started; stopping rebake")
        direction = record["donorDirection"]
        orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
        for obj in [scene.camera] + scene.lights:
            obj.matrix_world = orbit @ scene.bases[obj.name]
        extra = {}
        if is_attack and procedural is not None:
            phase = record["targetPhaseIndex"]
            blend, travel = ATTACK_KEYS[phase]
            set_tracks_muted(attack_rigs, True)
            apply_pose(scene.rig, reference_pose)
            apply_pose(scene.horse_rig, scene.horse_reference)
            apply_pose(flag_rig, flag_poses[phase])
            bpy.context.view_layer.update()
            # Pennant first, on the approved carry spear at the idle pose (same flutter phase).
            carry.set_carry(scene.lance)
            forward, horse_axes = carry.horse_forward(scene.horse_rig)
            result = carry_pennant(scene, registration, -forward, carry.DEFAULT_CLOTH_DRAPE, False)
            baked = result.pop("baked")
            carry_now = scene.lance_mesh.matrix_world.copy()
            spear_target = procedural_spear(procedural["carry"], procedural["strikeGrip"],
                                            procedural["strikeDir"], blend, travel)
            arm = procedural["arm"][phase]
            roll = Matrix.Rotation(math.radians(arm["roll"]), 4, "Z")
            hand_target = spear_target @ roll @ procedural["rel"].inverted()
            apply_pose(scene.rig, arm["pose"])
            bpy.context.view_layer.update()
            ik = {"pole": arm["pole"], "wristBendDegrees": arm["bend"], "handRollDegrees": arm["roll"]}
            hand_now = scene.bone_world("Bip01 R Hand")
            hand_error = (hand_now.translation - hand_target.translation).length
            final_spear = spear_target  # the spear is the driver: rendered exactly on its path
            baked.matrix_world = final_spear @ carry_now.inverted() @ baked.matrix_world
            scene.lance_mesh.matrix_world = final_spear
            bpy.context.view_layer.update()
            style_pennant([baked], opt.pennant_style, opt.pennant_albedo)
            grip, tip = scene.spear()
            axis = (tip - grip).normalized()
            thrust = blend >= 1.0
            line_o = procedural["strikeGrip"] + procedural["strikeDir"] * SPEAR_LENGTH
            line_d = procedural["strikeDir"]
            off = tip - line_o
            tip_line_dev = (off - line_d * off.dot(line_d)).length if thrust else None
            shaft_line_angle = math.degrees(axis.angle(line_d)) if thrust else None
            if thrust and (tip_line_dev > 0.005 * SPEAR_LENGTH or shaft_line_angle > 1.0):
                raise RuntimeError(f"Thrust leaves its line: {key} dev={tip_line_dev} ang={shaft_line_angle}")
            deps = bpy.context.evaluated_depsgraph_get()
            hev = horse_mesh.evaluated_get(deps)
            hm = hev.to_mesh()
            hverts = [hev.matrix_world @ v.co for v in hm.vertices]
            hbvh = BVHTree.FromPolygons(hverts, [list(pg.vertices) for pg in hm.polygons])
            hev.to_mesh_clear()
            cverts = [baked.matrix_world @ v.co for v in baked.data.vertices]
            cbvh = BVHTree.FromPolygons(cverts, [list(pg.vertices) for pg in baked.data.polygons])
            overlaps = len(hbvh.overlap(cbvh))
            cloth_gap = min(hbvh.find_nearest(v)[3] for v in cverts)
            shaft_gap = min(hbvh.find_nearest(grip + (tip - grip) * (i / 20))[3] for i in range(21))
            yaw_dev = abs(math.degrees(math.atan2(axis.x, -axis.y)))
            d_carry = spear_axis(procedural["carry"])
            transport = d_carry.rotation_difference(axis)
            residual = (final_spear.to_quaternion() @ procedural["carry"].to_quaternion().inverted()
                        ) @ transport.inverted()
            roll_change = math.degrees(residual.angle)
            if overlaps:
                raise RuntimeError(f"Pennant intersects the horse: {key} ({overlaps} pairs)")
            extra = {"procedural": True, "variant": procedural["variant"], "blend": blend, "travel": travel,
                     "thrustFrame": thrust, "elevationDegrees": math.degrees(math.asin(axis.z)),
                     "yawDeviationDegrees": yaw_dev, "rollChangeDegrees": roll_change,
                     "tipLineDeviation": tip_line_dev, "shaftLineAngleDegrees": shaft_line_angle,
                     "tipZ": tip.z, "horseHeadZ": procedural["horseHeadZ"],
                     "horseHeadTopZ": procedural["horseHeadTopZ"],
                     "tipMinusHorseHeadTopZ": tip.z - procedural["horseHeadTopZ"],
                     "pennantHorseOverlapPairs": overlaps, "pennantHorseMinDistance": cloth_gap,
                     "shaftHorseMinDistance": shaft_gap, "ik": ik, "handTargetError": hand_error,
                     "grip": list(grip), "tip": list(tip), "hand": list(hand_now.translation),
                     "clothVertices": [[round(v.x, 2), round(v.y, 2), round(v.z, 2)] for v in cverts],
                     "horseXYZ": ([[round(v.x, 1), round(v.y, 1), round(v.z, 1)] for v in hverts[::7]]
                                  if phase == 0 else None),
                     "pennant": {k: v for k, v in result.items()}}
        elif is_attack:
            phase = record["targetPhaseIndex"]
            donor = Fraction(max(0, min(15, phase - 1)), 15)
            # A render re-evaluates NLA animation and would discard manual pose edits, so
            # evaluate the donor pose, then MUTE the rigs' tracks and pose them explicitly.
            set_tracks_muted(attack_rigs, False)
            scene.set_phase(donor)
            attack_pose = pose_snapshot(scene.rig)
            set_tracks_muted(attack_rigs, True)
            weight = POSE_BLEND.get(phase, 0.0)
            apply_pose(scene.rig, attack_pose)
            blend_pose(scene.rig, reference_pose, weight)
            apply_pose(scene.horse_rig, scene.horse_reference)
            apply_pose(flag_rig, flag_poses[phase])
            bpy.context.view_layer.update()
            native = native_lance_matrix(scene)
            retarget = {}
            if opt.attack_retarget == "level-gaze":
                # UNIT-05j v4: the spear rides rigidly in the right hand (rel); lift the gaze
                # (spine/neck/head toward the idle pose, which looks ahead), then level the
                # thrust at horse-head height by turning forearm + hand, not the wrist alone.
                el0 = elevation(native)
                hand0 = scene.bone_world("Bip01 R Hand")
                rel = hand0.inverted() @ native
                gaze = 0.85 * (1 - smoothstep(el0 / 40.0)) * (1 - weight)
                if gaze > 0:
                    blend_bones(scene.rig, reference_pose, {n: w * gaze for n, w in GAZE_BONES.items()})
                native = scene.bone_world("Bip01 R Hand") @ rel
                d1 = (native.to_3x3() @ Vector((0, 0, 1))).normalized()
                el1 = math.degrees(math.asin(max(-1, min(1, d1.z))))
                grip1 = native.translation
                head_z = horse_head_z(scene.horse_rig)
                level_el = max(LEVEL_CLAMP[0], min(LEVEL_CLAMP[1], math.degrees(math.asin(
                    max(-1.0, min(1.0, (head_z - grip1.z) / TIP_LENGTH))))))
                if el1 >= 30:
                    target_el = el1
                elif el1 <= 0:
                    target_el = level_el
                else:
                    target_el = level_el + (el1 - level_el) * smoothstep(el1 / 30.0)
                heading = Vector((d1.x, d1.y, 0)).normalized()
                aim = (heading * math.cos(math.radians(target_el)) +
                       Vector((0, 0, math.sin(math.radians(target_el))))).normalized()
                delta = d1.rotation_difference(aim)
                if delta.angle > 1e-4:
                    axis, angle = delta.to_axis_angle()
                    rotate_bone_world(scene.rig, "Bip01 R Forearm", Quaternion(axis, angle * FOREARM_SHARE))
                    rotate_bone_world(scene.rig, "Bip01 R Hand", Quaternion(axis, angle * (1 - FOREARM_SHARE)))
                native = scene.bone_world("Bip01 R Hand") @ rel
                retarget = {"gazeWeight": gaze, "elevationAfterGaze": el1, "horseHeadZ": head_z,
                            "levelElevation": level_el, "targetElevation": target_el,
                            "correctionDegrees": math.degrees(delta.angle),
                            "headWorld": list(scene.bone_head("Bip01 Head"))}
            carry.set_carry(scene.lance)  # installed mount (pose-driven) -> approved carry
            carry_matrix = scene.lance_mesh.matrix_world.copy()
            el = elevation(native)
            s = max(weight, smoothstep((el - SPEAR_EL_BLEND[0]) / (SPEAR_EL_BLEND[1] - SPEAR_EL_BLEND[0])))
            scene.lance_mesh.matrix_world = blend_matrices(native, carry_matrix, s)
            bpy.context.view_layer.update()
            grip, tip = scene.spear()
            hand = scene.bone_head("Bip01 R Hand")
            extra = {"donorFraction": [donor.numerator, donor.denominator], "poseBlendToIdle": weight,
                     "spearBlendToCarry": s, "nativeElevationDegrees": el,
                     "finalElevationDegrees": elevation(scene.lance_mesh.matrix_world),
                     "grip": list(grip), "tip": list(tip), "gripToRHand": (grip - hand).length,
                     "retarget": retarget}
            if tip.z < 45:
                raise RuntimeError(f"Attack spear tip below Z45: {key} {tip.z}")
            forward, horse_axes = carry.horse_forward(scene.horse_rig)
            result = carry_pennant(scene, registration, -forward, carry.DEFAULT_CLOTH_DRAPE, False)
            baked = result.pop("baked")
            style_pennant([baked], opt.pennant_style, opt.pennant_albedo)
            extra["pennant"] = {k: v for k, v in result.items()}
        elif opt.action == "lc_death":
            scene.set_phase(fraction)
            extra["lanceAdjustment"] = art.lift_lance_about_grip(scene.lance, job["settings"]["deathMinimumTipZ"])
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Detached pennant: {key}")
            extra["hang"] = art.hang_flag(registration, scene.flag, job["settings"]["deathFlagGravityBlend"])
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            sc = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ \
                Matrix.Translation(-root)
            for obj in scene.flag:
                obj.matrix_world = sc @ obj.matrix_world
            bpy.context.view_layer.update()
            baked = None
        else:
            target.assert_source_frames(record, scene.timelines, fraction, scene.freeze_horse)
            scene.set_phase(fraction)
            forward, horse_axes = carry.horse_forward(scene.horse_rig)
            spear = carry.set_carry(scene.lance)
            result = carry_pennant(scene, registration, -forward, carry.DEFAULT_CLOTH_DRAPE, True)
            baked = result.pop("baked")
            style_pennant([baked], opt.pennant_style, opt.pennant_albedo)
            extra = {"spear": spear, "pennant": result}
        pivot = world_to_camera_view(bscene, scene.camera, Vector(record["groundAnchorWorld"]))
        expected = record["groundPivotBottomOriginNormalized"]
        if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
            raise RuntimeError(f"Ground pivot shifted: {key}")
        flag_objs = [baked] if baked is not None else [o for o in scene.flag if o.type == "MESH"]
        if baked is not None:
            registration.flag_mesh.hide_render = True
        visible = [o for name, group in scene.groups.items() if name != "flag" for o in group
                   if o.type == "MESH"] + flag_objs
        projected = [world_to_camera_view(bscene, scene.camera, p) for p in motion.mesh_vertices(visible)]
        limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                  [max(p.x for p in projected), max(p.y for p in projected)]]
        if any(v <= 0 or v >= 1 for pair in limits for v in pair):
            raise RuntimeError(f"Canvas clipping: {key}: {limits}")
        flag_min_z = min(p.z for p in motion.mesh_vertices(flag_objs))
        if flag_min_z < -0.05:
            raise RuntimeError(f"Pennant clips ground: {key}")
        shadow = base.projected_shadow_triangles(scene.groups, scene.camera, size, direction)
        frozen_shadow = json.loads((frozen_raw / "shadow" / f"{base_key}.json").read_text(encoding="utf-8"))
        shadow_identical = shadow == frozen_shadow["triangles"]
        rider_horse = base.projected_shadow_triangles({**scene.groups, "shield": []}, scene.camera,
                                                      size, direction)
        rider_horse_identical = rider_horse == frozen_shadow["triangles"][:len(rider_horse)]
        if not is_attack and not rider_horse_identical:
            raise RuntimeError(f"Rider/horse geometry differs from frozen v2: {key}")
        if not is_attack and opt.shield == "installed" and not shadow_identical:
            raise RuntimeError(f"Rider/horse/shield geometry differs from frozen v2: {key}")
        shadow_path = raw / "shadow" / f"{key}.json"
        target.write_json_atomic(shadow_path, {"groups": ["rider", "horse", "shield"], "triangles": shadow,
                                               "shadowSlopeWorld": list(orbit @ base.SHADOW_SLOPE)})
        color, mask = raw / "color" / f"{key}.png", raw / "mask" / f"{key}_m.png"
        base.restore_materials(scene.groups, beauty)
        if baked is not None:
            baked.data.materials.clear()
            baked.data.materials.append(beauty[registration.flag_mesh.name][0][0])
            for polygon in baked.data.polygons:
                polygon.material_index = 0
                polygon.use_smooth = opt.pennant_style == "cloth"
        bscene.view_settings.view_transform, bscene.view_settings.look = "Standard", job["settings"]["look"]
        base.render_png(color)
        if is_attack and record["targetPhaseIndex"] in closeup_phases:
            cam = scene.camera
            saved, ortho = cam.matrix_world.copy(), cam.data.ortho_scale
            focus = scene.bone_head("Bip01 Neck")
            tgt = Vector(target.camera_settings(plan)["settings"]["cameraTargetWorld"])
            cam.matrix_world = Matrix.Translation(focus - tgt) @ cam.matrix_world
            cam.data.ortho_scale = 244.0
            bpy.context.view_layer.update()
            (out / "closeups").mkdir(exist_ok=True)
            base.render_png(out / "closeups" / f"{key}-head4x.png")
            cam.matrix_world, cam.data.ortho_scale = saved, ortho
            bpy.context.view_layer.update()
        base.restore_materials(scene.groups, masks)
        if baked is not None:
            baked.data.materials.clear()
            baked.data.materials.append(masks[registration.flag_mesh.name][0][0])
        bscene.view_settings.view_transform, bscene.view_settings.look = "Raw", "None"
        base.render_png(mask)
        if baked is not None:
            registration.flag_mesh.hide_render = False
            mesh = baked.data
            bpy.data.objects.remove(baked, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        meta = {"schema": SCHEMA, "key": key, "sourceKey": key,
                "baseJobSha256": idle.FROZEN_JOB_SHA256.lower(),
                "pixelsPerUnit": job["settings"]["pixelsPerUnit"], "samples": opt.samples,
                "nativeAliases": aliases, "baseRenderKey": base_key,
                "attackVariant": opt.attack_variant if is_attack else None,
                "donorClip": opt.action, "riderClip": scene_clip, "donorDirection": direction,
                "targetPhaseIndex": record["targetPhaseIndex"],
                "targetPhaseFraction": record["targetPhaseFraction"], "sourceFrames": record["sourceFrames"],
                "pivotBottomOrigin": [pivot.x, pivot.y], "shadowGroups": ["rider", "horse", "shield"],
                "shadowTriangleCount": len(shadow), "shadowIdenticalToFrozenV2": shadow_identical,
                "riderHorseShadowIdenticalToFrozenV2": rider_horse_identical, "shield": shield_info,
                "lighting": lighting, "pennantStyle": opt.pennant_style,
                "pennantAlbedo": opt.pennant_albedo, "flagMinWorldZ": flag_min_z,
                "projectedBounds": limits, "detail": extra,
                "outputs": {"color": {"file": str(color.relative_to(raw)), "sha256": target.sha256(color)},
                            "mask": {"file": str(mask.relative_to(raw)), "sha256": target.sha256(mask)},
                            "shadow": {"file": str(shadow_path.relative_to(raw)),
                                       "sha256": target.sha256(shadow_path)}}}
        target.write_json_atomic(meta_path, json.loads(json.dumps(meta, default=list)))
        rows.append(meta)
        print(f"HOBILAR_REBAKE_V3={key}", flush=True)
    summary = {"schema": "hobilar-rebake-v3-manifest-v1", "action": opt.action, "mode": opt.mode,
               "samples": opt.samples, "lighting": lighting, "pennantStyle": opt.pennant_style,
               "status": "offline candidate only; no atlas install or game change",
               "keys": [row["key"] for row in rows]}
    target.write_json_atomic(manifest_path, json.loads(json.dumps(summary, default=list)))
    print("HOBILAR_REBAKE_V3_MANIFEST=" + str(manifest_path), flush=True)


if __name__ == "__main__":
    main()
