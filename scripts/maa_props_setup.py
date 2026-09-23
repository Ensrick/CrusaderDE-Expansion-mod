"""Attach Men-at-Arms proof props to the SC2 23-bone character rig.

For offline Blender background renders only. The shield is continuously strapped
to the left forearm near Prop2 (left hand). The native spear and drawn arming sword use Prop1 (right
hand); a second sword copy is visible inside an authored hip scabbard when the
weapon is not drawn. The source models remain local under ignored output/.

Call `setup_props(rig)` once while an idle action is active, then for each proof
frame call `scene.frame_set(frame); set_loadout(props, mode); update_props(props,
rig)`. Native action-to-socket orientation must be visually reviewed; this
module makes no assertion that every attack already has clearances or continuity.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "output/shc2-men-at-arms"
SPEAR_JSON = SOURCE / "props-proof-v1/spear-high-model.json"
SHIELD_OBJ = SOURCE / "shield-source-v1/Kite_Shield_OBJ.obj"
SHIELD_BASE = SOURCE / "2d-candidates/shield-team-cross-v1/kite-shield-neutral-basecolor.png"
SHIELD_MASK = SOURCE / "2d-candidates/shield-team-cross-v1/kite-shield-cross-team-mask.png"
SHIELD_NORMAL = SOURCE / "shield-source-v1/1K/Kite_shield_low_Kite_Shield_Normal.tga"
SWORD_FBX = SOURCE / "sword-source-v1/source/arming sword 241012.fbx"
SWORD_TEXTURES = SOURCE / "sword-source-v1/textures"

# Model units: SC2 man_of_arms.high.model measures Z=0..221. The shield's
# first proof was 84 high and 33 wide; the author's requested 2.25x makes it
# ~189 high and ~75 wide. The arming sword grows 15% from the 87-unit proof.
SHIELD_SCALE = 8.0 * 2.25
SWORD_LENGTH = 87.0 * 1.15
SHEATH_TOP_Z = 135.0
SHEATH_ANGLE_DEGREES = 18.0
SHIELD_ARM_BACK_CLEARANCE = 12.0
SHIELD_ARM_ATTACH_LOCAL_Z = 32.0
# The donor actions are not shield-authored. Following the forearm's full
# rotation makes this tall shield turn horizontal during the thrust, so keep
# its long axis nearly vertical while its upper back follows the forearm.
SHIELD_PITCH_DEGREES = -12.0
SHIELD_MIN_ARM_BACK_CLEARANCE = 7.0  # ~5-unit fist radius, plus 2 units air
SWORD_GUARD_MOUTH_CLEARANCE = 3.0
TEAM_RED = (0.80, 0.10, 0.18, 1.0)


def _principled(name: str, color, metallic: float, roughness: float):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def _shield_material(team_color=TEAM_RED):
    for path in (SHIELD_BASE, SHIELD_MASK):
        if not path.is_file():
            raise FileNotFoundError(path)
    mat = _principled("MAA_Kite_Shield_Team_Proof", (0.8, 0.8, 0.8, 1), 0.10, 0.55)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    base = nodes.new("ShaderNodeTexImage")
    base.name = "Shield neutral base"
    base.image = bpy.data.images.load(str(SHIELD_BASE), check_existing=True)
    mask = nodes.new("ShaderNodeTexImage")
    mask.name = "Shield team cross mask"
    mask.image = bpy.data.images.load(str(SHIELD_MASK), check_existing=True)
    mask.image.colorspace_settings.name = "Non-Color"
    tint = nodes.new("ShaderNodeMixRGB")
    tint.name = "Texture detail times owner color"
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    tint.inputs[2].default_value = team_color
    links.new(base.outputs["Color"], tint.inputs[1])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.name = "Cross only"
    mix.blend_type = "MIX"
    links.new(mask.outputs["Color"], mix.inputs[0])
    links.new(base.outputs["Color"], mix.inputs[1])
    links.new(tint.outputs["Color"], mix.inputs[2])
    links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    if SHIELD_NORMAL.is_file():
        normal_image = nodes.new("ShaderNodeTexImage")
        normal_image.image = bpy.data.images.load(str(SHIELD_NORMAL), check_existing=True)
        normal_image.image.colorspace_settings.name = "Non-Color"
        normal_node = nodes.new("ShaderNodeNormalMap")
        normal_node.inputs["Strength"].default_value = 0.45
        links.new(normal_image.outputs["Color"], normal_node.inputs["Color"])
        links.new(normal_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_native_spear():
    if not SPEAR_JSON.is_file():
        raise FileNotFoundError(f"Run scripts/maa_props_extract.py first: {SPEAR_JSON}")
    data = json.loads(SPEAR_JSON.read_text(encoding="utf-8"))
    faces = [data["indices"][i:i + 3] for i in range(0, len(data["indices"]), 3)]
    mesh = bpy.data.meshes.new("MAA_SC2_NativeSpearMesh")
    mesh.from_pydata(data["positions"], [], faces)
    mesh.update()
    if data.get("uv"):
        uv_layer = mesh.uv_layers.new(name="NativeUV")
        for poly in mesh.polygons:
            for loop_id in poly.loop_indices:
                v_id = mesh.loops[loop_id].vertex_index
                uv_layer.data[loop_id].uv = data["uv"][v_id]
    wood = _principled("MAA_Spear_WeatheredWood", (0.36, 0.20, 0.09, 1), 0.0, 0.75)
    steel = _principled("MAA_Spear_BrightSteel", (0.53, 0.57, 0.59, 1), 0.8, 0.28)
    mesh.materials.append(wood)
    mesh.materials.append(steel)
    for poly in mesh.polygons:
        z = sum(mesh.vertices[mesh.loops[i].vertex_index].co.z for i in poly.loop_indices) / len(poly.loop_indices)
        # This donor spear's broad, bladed head starts at Z≈96; its extreme
        # tip is at Z=144. A Z>110 cut would leave most of the blade brown.
        poly.material_index = 1 if z > 95 else 0
    obj = bpy.data.objects.new("MAA_Spear", mesh)
    bpy.context.collection.objects.link(obj)
    return [obj]


def _import_shield(team_color=TEAM_RED):
    if not SHIELD_OBJ.is_file():
        raise FileNotFoundError(SHIELD_OBJ)
    before = set(bpy.data.objects)
    if hasattr(bpy.ops.wm, "obj_import"):
        bpy.ops.wm.obj_import(filepath=str(SHIELD_OBJ), forward_axis="Y", up_axis="Z")
    else:
        bpy.ops.import_scene.obj(filepath=str(SHIELD_OBJ), axis_forward="Y", axis_up="Z")
    imported = [obj for obj in bpy.data.objects if obj not in before and obj.type == "MESH"]
    if not imported:
        raise RuntimeError("Kite shield OBJ imported without a mesh")
    # Bake the importer transform first. Original OBJ has Y as long axis and
    # front at high Z. (x, -z, y) makes it upright with front toward body -Y.
    all_source = [obj.matrix_world @ v.co for obj in imported for v in obj.data.vertices]
    low_y = min(v.y for v in all_source)
    high_y = max(v.y for v in all_source)
    low_z = min(v.z for v in all_source)
    high_z = max(v.z for v in all_source)
    center_y = (low_y + high_y) / 2
    center_z = (low_z + high_z) / 2
    mat = _shield_material(team_color)
    results = []
    for index, source in enumerate(imported):
        baked = source.data.copy()
        baked.transform(source.matrix_world)
        for vert in baked.vertices:
            x, y, z = vert.co
            vert.co = Vector((x, -(z - center_z), y - center_y)) * SHIELD_SCALE
        baked.materials.clear()
        baked.materials.append(mat)
        for poly in baked.polygons:
            poly.material_index = 0
        obj = bpy.data.objects.new(f"MAA_Shield_{index:02d}", baked)
        bpy.context.collection.objects.link(obj)
        results.append(obj)
    for source in imported:
        bpy.data.objects.remove(source, do_unlink=True)
    return results


def _repair_fbx_image_paths():
    for image in bpy.data.images:
        filename = Path(image.filepath.replace("\\", "/")).name
        candidate = SWORD_TEXTURES / filename
        if filename and candidate.is_file():
            image.filepath = str(candidate)
            image.reload()


def _sword_materials():
    """Use the downloaded CC-BY PBR maps explicitly; never trust FBX paths.

    The FBX remembers the creator's drive letters, which rendered as magenta
    even when a same-named image existed locally. Replacing its material slots
    with these materials guarantees that both drawn and sheathed copies read
    only the staged local files.
    """
    metal_path = SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_COL_4K_M.jpg"
    leather_path = SWORD_TEXTURES / "FabricLeatherBlack001_COL_4K.jpg"
    for path in (metal_path, leather_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    def make(name, path, metallic, roughness):
        mat = _principled(name, (1, 1, 1, 1), metallic, roughness)
        image = mat.node_tree.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(path), check_existing=True)
        mat.node_tree.links.new(image.outputs["Color"],
                                mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])
        return mat

    return (make("MAA_ArmingSword_Steel", metal_path, 0.90, 0.21),
            make("MAA_ArmingSword_LeatherGrip", leather_path, 0.02, 0.61))


def _import_sword():
    if not SWORD_FBX.is_file():
        raise FileNotFoundError(SWORD_FBX)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(SWORD_FBX), use_image_search=False)
    imported = [obj for obj in bpy.data.objects if obj not in before]
    sources = [obj for obj in imported if obj.type == "MESH"]
    if not sources:
        raise RuntimeError("Sword FBX imported without a mesh")
    _repair_fbx_image_paths()
    geometry = []
    for source in sources:
        baked = source.data.copy()
        baked.transform(source.matrix_world)
        geometry.append((source.name, baked))
    for source in imported:
        bpy.data.objects.remove(source, do_unlink=True)
    all_points = [tuple(vert.co) for _, mesh in geometry for vert in mesh.vertices]
    lows = [min(p[i] for p in all_points) for i in range(3)]
    highs = [max(p[i] for p in all_points) for i in range(3)]
    ranges = [highs[i] - lows[i] for i in range(3)]
    axis = max(range(3), key=lambda i: ranges[i])
    if ranges[axis] <= 0:
        raise RuntimeError("Sword source is degenerate")
    # The guard has the widest cross section near the hilt. Compare both ends
    # to determine which way the blade points. This is a fit heuristic; review.
    other = [i for i in range(3) if i != axis]
    lo_end = [p for p in all_points if p[axis] < lows[axis] + 0.25 * ranges[axis]]
    hi_end = [p for p in all_points if p[axis] > highs[axis] - 0.25 * ranges[axis]]

    def width(points):
        return max((max(p[i] for p in points) - min(p[i] for p in points)) for i in other) if points else 0.0

    hilt_low = width(lo_end) >= width(hi_end)
    tip_sign = 1 if hilt_low else -1
    long_axis = Vector(tuple(tip_sign if i == axis else 0 for i in range(3)))
    rotation = long_axis.rotation_difference(Vector((0, 0, 1))).to_matrix()
    grip_projected = (lows[axis] if hilt_low else highs[axis]) + tip_sign * 0.16 * ranges[axis]
    origin = Vector(tuple(grip_projected if i == axis else (lows[i] + highs[i]) / 2 for i in range(3)))
    scale = SWORD_LENGTH / ranges[axis]
    steel, leather = _sword_materials()
    meshes = []
    material_choices = {}
    for index, (name, baked) in enumerate(geometry):
        for vert in baked.vertices:
            vert.co = (rotation @ (vert.co - origin)) * scale
        # FBX Box1399 is the short grip body. The long blade, wide crossguard,
        # pommel and end fitting are all steel. This fixed donor is hash-pinned
        # in the proof manifest; audit names to catch a changed import order.
        choice = leather if name.startswith("Box1399") else steel
        material_choices[name] = choice.name
        baked.materials.clear()
        baked.materials.append(choice)
        for poly in baked.polygons:
            poly.material_index = 0
        obj = bpy.data.objects.new(f"MAA_Sword_{index:02d}_{name[:18]}", baked)
        bpy.context.collection.objects.link(obj)
        meshes.append(obj)
    normalized = [tuple(vert.co) for obj in meshes for vert in obj.data.vertices]
    part_bounds = {}
    for name, obj in zip((name for name, _ in geometry), meshes):
        points = [tuple(vert.co) for vert in obj.data.vertices]
        part_bounds[name] = {
            "min": [min(p[i] for p in points) for i in range(3)],
            "max": [max(p[i] for p in points) for i in range(3)],
        }
    audit = {
        "sourceBounds": {"min": lows, "max": highs},
        "longAxis": "XYZ"[axis], "hiltAtLowEnd": hilt_low,
        "endWidths": {"low": width(lo_end), "high": width(hi_end)},
        "scale": scale, "totalLengthTarget": SWORD_LENGTH,
        "normalizedBounds": {"min": [min(p[i] for p in normalized) for i in range(3)],
                             "max": [max(p[i] for p in normalized) for i in range(3)]},
        "parts": [name for name, _ in geometry],
        "partBounds": part_bounds,
        "assignedMaterials": material_choices,
    }
    return meshes, audit


def _frustum(name, z0, z1, radius0, radius1, mat, *, x0=0, x1=0,
             sides=8, depth_ratio=0.55):
    verts = []
    for z, x, r in ((z0, x0, radius0), (z1, x1, radius1)):
        for i in range(sides):
            a = 2 * math.pi * i / sides
            verts.append((x + math.cos(a) * r, math.sin(a) * r * depth_ratio, z))
    faces = [tuple(range(sides - 1, -1, -1)), tuple(range(sides, sides * 2))]
    faces += [(i, (i + 1) % sides, (i + 1) % sides + sides, i + sides) for i in range(sides)]
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    for index, poly in enumerate(mesh.polygons):
        if index >= 2:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _make_sheath(cavity_length: float):
    leather = _principled("MAA_Sheath_DarkLeather", (0.075, 0.039, 0.022, 1), 0.0, 0.72)
    metal = _principled("MAA_Sheath_NeutralSteel", (0.25, 0.27, 0.29, 1), 0.72, 0.42)
    # Local origin = scabbard throat. Size the cavity from the actual normalized
    # blade length and keep a little air below the tip. Fittings are neutral
    # steel rather than the previous unwanted gold/brass.
    # In the first light pass its ~3.7-unit deep side silhouette read as a
    # flat stick. The 8.2-unit top width / ~5.7-unit depth below is midway
    # between that and the rejected broad ~11.4-unit early sheath.
    main = _frustum("MAA_Sheath", -cavity_length, -2, 1.05, 4.10, leather,
                    sides=12, depth_ratio=0.70)
    mouth = _frustum("MAA_Sheath_Throat", -3, 1.5, 4.25, 4.45, metal,
                     sides=12, depth_ratio=0.70)
    upper_band = _frustum("MAA_Sheath_UpperBand", -12, -9, 3.75, 3.85, metal,
                          sides=12, depth_ratio=0.70)
    chape = _frustum("MAA_Sheath_Chape", -cavity_length - 1, -cavity_length + 6,
                     1.1, 1.5, metal,
                     sides=12, depth_ratio=0.70)
    return [main, mouth, upper_band, chape]


def _socket(rig, name: str) -> Matrix:
    bone = rig.pose.bones.get(name)
    if bone is None:
        raise KeyError(f"Missing SC2 prop socket {name}")
    return rig.matrix_world @ bone.matrix


def _group(name: str, objs):
    root = bpy.data.objects.new(name + "_ROOT", None)
    bpy.context.collection.objects.link(root)
    for obj in objs:
        obj.parent = root
        obj.matrix_parent_inverse.identity()
    return root


def _position(root, desired_world: Matrix, rig, bone: str, offsets: dict):
    socket = _socket(rig, bone)
    offsets[root.name] = (bone, socket.inverted() @ desired_world)
    root.matrix_world = desired_world


def _shield_world(rig, shield_back_y: float):
    """Keep the kite shield upright, with an arm-fitted back in every pose.

    Its back strap follows a point on the elbow-to-hand segment. The donor
    forearm may swing nearly horizontal, but the shield must remain vertical
    enough to cover the body instead of becoming a shelf across the torso.
    The small forward safety shift keeps the fist behind the shield's back.
    """
    elbow = rig.matrix_world @ rig.pose.bones["Bip01 L Forearm"].head
    hand = _socket(rig, "Bip01 Prop2").translation
    rotation = (rig.matrix_world.to_quaternion().to_matrix()
                @ Matrix.Rotation(math.radians(SHIELD_PITCH_DEGREES), 3, "X"))
    strap_point = Vector((0, shield_back_y + SHIELD_ARM_BACK_CLEARANCE,
                          SHIELD_ARM_ATTACH_LOCAL_Z))
    forearm_strap_target = elbow.lerp(hand, 0.55)
    center = forearm_strap_target - rotation @ strap_point
    world = Matrix.Translation(center) @ rotation.to_4x4()
    inverse = world.inverted()
    current_clearance = min((inverse @ point).y - shield_back_y
                            for point in (elbow, hand))
    forward_shift = max(0.0, SHIELD_MIN_ARM_BACK_CLEARANCE - current_clearance)
    if forward_shift:
        center -= rotation @ Vector((0, forward_shift, 0))
        world = Matrix.Translation(center) @ rotation.to_4x4()
    return world, forward_shift


def _forearm_strap_vertices(rig, shield_world: Matrix, shield_back_y: float):
    """Two small leather cuffs and back bridges in shield-local coordinates."""
    inverse = shield_world.inverted()
    elbow = inverse @ (rig.matrix_world @ rig.pose.bones["Bip01 L Forearm"].head)
    hand = inverse @ _socket(rig, "Bip01 Prop2").translation
    along = (hand - elbow).normalized()
    side = Vector((1, 0, 0))
    side -= along * side.dot(along)
    side.normalize()
    toward_shield = along.cross(side).normalized()
    if toward_shield.y > 0:
        toward_shield = -toward_shield
    verts = []
    faces = []
    segments = 12
    cuff_radius = 6.0
    cuff_width = 4.0
    for fraction in (0.35, 0.70):
        center = elbow.lerp(hand, fraction)
        start = len(verts)
        for axial in (-0.5, 0.5):
            for index in range(segments):
                theta = 2 * math.pi * index / segments
                point = (center + along * (axial * cuff_width)
                         + side * (math.cos(theta) * cuff_radius)
                         + toward_shield * (math.sin(theta) * cuff_radius))
                verts.append(tuple(point))
        for index in range(segments):
            faces.append((start + index, start + (index + 1) % segments,
                          start + segments + (index + 1) % segments,
                          start + segments + index))
        # A narrow leather bridge ties the forearm cuff to the wood back. It
        # is recalculated for every donor pose, rather than floating in idle.
        on_cuff = center + toward_shield * cuff_radius
        on_shield = Vector((center.x, shield_back_y - 0.6, center.z))
        bridge_start = len(verts)
        for point in (on_cuff - along * 2, on_cuff + along * 2,
                      on_shield + along * 2, on_shield - along * 2):
            verts.append(tuple(point))
        faces.append(tuple(range(bridge_start, bridge_start + 4)))
    return verts, faces


def _make_forearm_straps(rig, shield_world: Matrix, shield_back_y: float):
    vertices, faces = _forearm_strap_vertices(rig, shield_world, shield_back_y)
    mesh = bpy.data.meshes.new("MAA_Shield_ForearmStrapsMesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(_principled("MAA_Shield_DarkLeatherStraps",
                                      (0.105, 0.055, 0.035, 1), 0.0, 0.72))
    mesh.update()
    obj = bpy.data.objects.new("MAA_Shield_ForearmStraps", mesh)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = shield_world
    return obj


def _update_forearm_straps(obj, rig, shield_world: Matrix, shield_back_y: float):
    vertices, _ = _forearm_strap_vertices(rig, shield_world, shield_back_y)
    if len(vertices) != len(obj.data.vertices):
        raise RuntimeError("Shield strap topology changed between proof frames")
    obj.matrix_world = shield_world
    for vertex, point in zip(obj.data.vertices, vertices):
        vertex.co = point
    obj.data.update()


def setup_props(rig, *, source_root=ROOT, team_color=TEAM_RED):
    """Return grouped props and offset metadata; requires an active idle pose.

    Geometry/source sizes are machine-checked, but the fit is a candidate until
    the rendered action strip is inspected. `source_root` is reserved for a
    future alternate local source tree and currently must be this checkout.
    """
    if Path(source_root).resolve() != ROOT.resolve():
        raise ValueError("This proof reads only the current checkout's staged sources")
    if rig.type != "ARMATURE":
        raise TypeError("rig must be the imported SC2 Men-at-Arms armature")
    spear = _group("MAA_Spear", _make_native_spear())
    shield = _group("MAA_Shield", _import_shield(team_color))
    sword_meshes, sword_audit = _import_sword()
    sword = _group("MAA_Sword_Draw", sword_meshes)
    sheathed_parts = []
    for index, source in enumerate(sword_meshes):
        clone = bpy.data.objects.new(f"MAA_Sword_Sheathed_{index:02d}", source.data.copy())
        bpy.context.collection.objects.link(clone)
        sheathed_parts.append(clone)
    sheathed = _group("MAA_Sword_Sheathed", sheathed_parts)
    guard_name, guard_bounds = max(
        sword_audit["partBounds"].items(),
        key=lambda item: item[1]["max"][0] - item[1]["min"][0],
    )
    guard_high_z = guard_bounds["max"][2]
    mouth_high_z = 1.5
    hilt_lift = max(7.0, guard_high_z + mouth_high_z + SWORD_GUARD_MOUTH_CLEARANCE)
    blade_tip_z = sword_audit["normalizedBounds"]["max"][2]
    inserted_length = blade_tip_z - hilt_lift
    if inserted_length < 50:
        raise RuntimeError(f"Arming sword grip/guard fit is implausible: {sword_audit['partBounds']}")
    cavity_length = max(78.0, inserted_length + 5.0)
    sheath = _group("MAA_Sheath", _make_sheath(cavity_length))
    bpy.context.view_layer.update()

    right = _socket(rig, "Bip01 Prop1").translation
    left = _socket(rig, "Bip01 Prop2").translation
    pelvis = _socket(rig, "Bip01 Pelvis").translation
    offsets = {}
    # Calibrate each rigid prop in world/model axes at the current idle frame,
    # then retain that offset relative to its animated socket on later frames.
    spear_world = Matrix.Translation(right) @ Matrix.Rotation(math.radians(13), 4, "X")
    _position(spear, spear_world, rig, "Bip01 Prop1", offsets)
    sword_world = Matrix.Translation(right) @ Matrix.Rotation(math.radians(43), 4, "X")
    _position(sword, sword_world, rig, "Bip01 Prop1", offsets)
    # Kite face is model -Y and the back/straps sit on +Y. Fit its upper back
    # to the left forearm, but avoid inheriting a horizontal attack rotation.
    shield_back_y = _local_bounds(shield)["max"][1]
    shield_world, shield_forward_shift = _shield_world(rig, shield_back_y)
    shield.matrix_world = shield_world
    shield_straps = _make_forearm_straps(rig, shield_world, shield_back_y)
    # The trial scabbard at X=+27 sat behind the enlarged left-arm shield.
    # Wear this new authored scabbard on the right hip near the sword hand
    # (Prop1 idle X≈-36), with its lower tip slanting inward for a draw.
    hip = Vector((-27, -14, SHEATH_TOP_Z))
    sheath_world = Matrix.Translation(hip) @ Matrix.Rotation(math.radians(-SHEATH_ANGLE_DEGREES), 4, "Y")
    _position(sheath, sheath_world, rig, "Bip01 Pelvis", offsets)
    # Source blade points +Z. Raise the hilt until the widest guard geometry
    # clears the top fitting, then turn the blade down the angled cavity.
    sheathed_world = (sheath_world @ Matrix.Translation((0, 0, hilt_lift))
                      @ Matrix.Rotation(math.pi, 4, "X"))
    _position(sheathed, sheathed_world, rig, "Bip01 Pelvis", offsets)
    bpy.context.view_layer.update()
    props = {
        "spear": [spear, *spear.children],
        "shield": [shield, *shield.children, shield_straps],
        "sword": [sword, *sword.children],
        "sheathed_sword": [sheathed, *sheathed.children],
        "sheath": [sheath, *sheath.children],
        "_roots": {"spear": spear, "shield": shield, "sword": sword,
                   "sheathed_sword": sheathed, "sheath": sheath,
                   "shield_straps": shield_straps},
        "_offsets": offsets,
        "_shield_back_y": shield_back_y,
        "_shield_last_forward_shift": shield_forward_shift,
        "_audit": {"sword": sword_audit,
                   "sheathFit": {"guardPart": guard_name,
                                 "guardHighZ": guard_high_z,
                                 "mouthHighZ": mouth_high_z,
                                 "hiltLift": hilt_lift,
                                 "guardClearanceAboveMouth": hilt_lift - guard_high_z - mouth_high_z,
                                 "bladeTipFromGrip": blade_tip_z,
                                 "bladeInsertedLength": inserted_length,
                                 "cavityLength": cavity_length,
                                 "tipClearanceInsideCavity": cavity_length - inserted_length,
                                 "hipAngleDegrees": -SHEATH_ANGLE_DEGREES,
                                 "hipWorld": list(hip)},
                   "sourceFiles": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (SPEAR_JSON, SHIELD_OBJ, SHIELD_BASE, SHIELD_MASK, SWORD_FBX)},
                   "geometryBounds": {"spear": _local_bounds(spear),
                                      "shield": _local_bounds(shield),
                                      "sword": _local_bounds(sword),
                                      "sheath": _local_bounds(sheath)},
                   "shieldFitPolicy": {"pitchDegrees": SHIELD_PITCH_DEGREES,
                                       "armBackClearanceAtStrap": SHIELD_ARM_BACK_CLEARANCE,
                                       "minimumArmBackClearance": SHIELD_MIN_ARM_BACK_CLEARANCE,
                                       "strapLocalZ": SHIELD_ARM_ATTACH_LOCAL_Z,
                                       "leatherCuffCount": 2},
                   "rightSocket": list(right), "leftSocket": list(left), "pelvisSocket": list(pelvis)},
    }
    props["_audit"]["shieldFitIdle"] = audit_shield_fit(props, rig)
    set_loadout(props, "spear")
    return props


def set_loadout(props, mode: str):
    """Set non-animated equipment state; shield and sheath remain visible."""
    if mode not in {"spear", "spear_throw", "throw_release", "sword"}:
        raise ValueError(mode)
    show_spear = mode in {"spear", "spear_throw"}
    show_sword = mode == "sword"
    visible = {"spear": show_spear, "shield": True, "sword": show_sword,
               "sheathed_sword": not show_sword, "sheath": True}
    for key, shown in visible.items():
        for obj in props[key]:
            obj.hide_render = not shown
            obj.hide_viewport = not shown


def update_props(props, rig):
    """Apply socket props and keep the oversized kite shield upright on arm."""
    for root_name, (bone, offset) in props["_offsets"].items():
        bpy.data.objects[root_name].matrix_world = _socket(rig, bone) @ offset
    shield_world, shift = _shield_world(rig, props["_shield_back_y"])
    props["_roots"]["shield"].matrix_world = shield_world
    _update_forearm_straps(props["_roots"]["shield_straps"], rig,
                           shield_world, props["_shield_back_y"])
    props["_shield_last_forward_shift"] = shift
    bpy.context.view_layer.update()


def audit_props(props):
    """JSON-serializable source and geometry fit report for the proof manifest."""
    return props["_audit"].copy()


def audit_shield_fit(props, rig):
    """Measure attached shield clearance at the rig's current pose.

    Positive back-plane distances mean the arm is BEHIND the shield face.
    Call after `update_props` in idle, an attack, or a spear throw; this does
    not mutate the scene and can be stored in a proof manifest.
    """
    root = props["_roots"]["shield"]
    bounds = _local_bounds(root)
    back_y = bounds["max"][1]
    inverse = root.matrix_world.inverted()
    elbow = rig.matrix_world @ rig.pose.bones["Bip01 L Forearm"].head
    hand = _socket(rig, "Bip01 Prop2").translation
    samples = []
    for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
        point = elbow.lerp(hand, fraction)
        local = inverse @ point
        samples.append({"armFractionElbowToHand": fraction,
                        "shieldLocal": [round(float(v), 4) for v in local],
                        "centerlineBehindBack": round(float(local.y - back_y), 4),
                        "insideShieldXY": abs(local.x) <= max(abs(bounds["min"][0]), bounds["max"][0])
                        and bounds["min"][2] <= local.z <= bounds["max"][2]})
    world_z = [float((obj.matrix_world @ v.co).z)
               for obj in root.children if obj.type == "MESH" for v in obj.data.vertices]
    return {"height": bounds["max"][2] - bounds["min"][2],
            "width": bounds["max"][0] - bounds["min"][0],
            "backPlaneLocalY": back_y,
            "forearm": samples,
            "minimumForearmCenterlineBehindBack": min(s["centerlineBehindBack"] for s in samples),
            "fistRadiusAllowance": 5.0,
            "fistClearanceBehindBack": samples[-1]["centerlineBehindBack"] - 5.0,
            "forwardSafetyShift": props["_shield_last_forward_shift"],
            "worldHeight": {"min": min(world_z), "max": max(world_z)},
            "sourceScale": SHIELD_SCALE}


def remove_native_hip_prop(body):
    """Optionally remove donor's short hip prop if it doubles the new sheath.

    The source's 44-face island is exactly faces 1360..1403 in the untouched
    high model. Do this only on a freshly imported body; it is irreversible for
    that in-memory mesh and deliberately not called from setup_props().
    """
    import bmesh  # type: ignore

    if body.type != "MESH" or len(body.data.polygons) != 1693:
        raise ValueError("Expected untouched SC2 Men-at-Arms high body")
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[index] for index in range(1360, 1404)], context="FACES")
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    if len(body.data.polygons) != 1649:
        raise RuntimeError("Native 44-face hip prop deletion missed its face range")


def _local_bounds(root):
    points = [tuple(vert.co) for child in root.children if child.type == "MESH"
              for vert in child.data.vertices]
    return {"min": [min(p[i] for p in points) for i in range(3)],
            "max": [max(p[i] for p in points) for i in range(3)]}
