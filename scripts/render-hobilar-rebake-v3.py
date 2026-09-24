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
            not out.name.startswith(("rebake-v3-", "rebake-v4-")):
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
    for key, record, fraction in selected:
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
        if is_attack:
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
        frozen_shadow = json.loads((frozen_raw / "shadow" / f"{key}.json").read_text(encoding="utf-8"))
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
                "nativeAliases": [item["sprite"] for item in groups_by_key[key]],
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
