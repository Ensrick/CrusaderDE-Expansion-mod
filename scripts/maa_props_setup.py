"""Attach Men-at-Arms proof props to the SC2 23-bone character rig.

For offline Blender background renders only. The shield has one rigid cuff on
the left forearm and a separate leather grip loop crossing the left fist. The native spear and drawn arming sword use Prop1 (right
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
# ~189 high and ~75 wide. The arming sword was previously 15% larger than the
# 87-unit proof; the author then requested +8% and another +10% for both the
# sword and its fitted scabbard. Keep the factors explicit for auditability.
SHIELD_SCALE = 8.0 * 2.25
SWORD_EQUIPMENT_SCALE = 1.08 * 1.10
SWORD_LENGTH = 87.0 * 1.15 * SWORD_EQUIPMENT_SCALE
SHEATH_TOP_Z = 113.0
# Keep the mouth against the anatomical left hip while canting the enlarged
# lower tip outward, clear of the left thigh and calf during the native walk.
SHEATH_ANGLE_DEGREES = 5.0  # negated below: -5 degrees about model Y
SHEATH_BACKWARD_ANGLE_DEGREES = 32.0
SWORD_SHEATH_EXTRA_HILT_LIFT = 1.25
SWORD_SHEATH_AXIAL_ROTATION_DEGREES = 90.0
SWORD_DRAW_AXIAL_ROTATION_DEGREES = 90.0
SWORD_CROSSGUARD_DEPTH_SCALE = 1.25
SWORD_CROSSGUARD_Z_SURFACE_PUSH = 0.70
# The front camera looks along -Y, so trim only the sheath's local X radii.
# Preserve Y depth: the rolled blade already has a close Y fit.
SHEATH_FRONT_WIDTH_SCALE = 0.94
SHEATH_RIM_FRONT_WIDTH_SCALE = 0.92
SHEATH_MOUTH_OUTER_HALF_X = 3.20 * SHEATH_FRONT_WIDTH_SCALE
SHEATH_MAIN_WALL = 0.55
SHIELD_ARM_BACK_CLEARANCE = 12.0
SHIELD_ARM_ATTACH_LOCAL_Z = 32.0
# Fit an upright plate once at the bent guard. Every later frame uses that one
# fixed transform relative to the left forearm bone.
SHIELD_GUARD_PITCH_DEGREES = -8.0
SHIELD_GUARD_YAW_DEGREES = 15.0
SHIELD_GUARD_ROLL_DEGREES = 0.0
SHIELD_MIN_ARM_BACK_CLEARANCE = 7.0  # ~5-unit fist radius, plus 2 units air
SHIELD_FOREARM_CUFF_RADIUS = 10.2
SHIELD_FOREARM_CUFF_BONE_LOCAL = Vector((11.9, 2.5, -0.8))
SHIELD_HAND_GRIP_HALF_WIDTH = 8.5
SHIELD_HAND_GRIP_FIST_OFFSET = 1.25  # grip bar enters the front of the closed fist
SHIELD_GRIP_HAND_LOCAL = Vector((8.15, 2.42, 2.65))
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
        _remove_misaligned_native_shield_straps(baked)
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


def _remove_misaligned_native_shield_straps(mesh):
    """Keep the five shield shell/rim islands; discard five molded strap islands.

    The source OBJ has ten disconnected components. Four 88-vertex leather
    bands and one 55-vertex backing patch sit horizontally above the actor's
    fist. They cannot be repositioned as a pair onto his near-vertical arm.
    Guard the exact component signature before touching geometry so a changed
    donor cannot silently lose shield wood or the team-color cross UVs.
    """
    if len(mesh.vertices) != 767 or len(mesh.polygons) != 1172:
        raise RuntimeError("Unexpected kite shield source topology; refusing strap removal")
    parent = list(range(len(mesh.vertices)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        a, b = root(a), root(b)
        if a != b:
            parent[b] = a

    for poly in mesh.polygons:
        indices = list(poly.vertices)
        for vertex in indices[1:]:
            union(indices[0], vertex)
    components = {}
    for index in range(len(mesh.vertices)):
        components.setdefault(root(index), []).append(index)
    signature = sorted(len(indices) for indices in components.values())
    if signature != [40, 55, 80, 80, 80, 80, 88, 88, 88, 88]:
        raise RuntimeError(f"Kite shield component signature changed: {signature}")
    remove = [index for indices in components.values() if len(indices) in (55, 88)
              for index in indices]
    if len(remove) != 407:
        raise RuntimeError(f"Expected 407 native strap vertices, got {len(remove)}")
    import bmesh  # type: ignore

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[index] for index in remove], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if len(mesh.vertices) != 360 or len(mesh.polygons) != 396:
        raise RuntimeError("Kite shield shell/rim changed while removing native straps")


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
    metal_roughness = SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_ROUGHNES.jpg"
    metal_metalness = SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_METALNES.jpg"
    metal_normal = SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_NRM16_4K.jpg"
    leather_path = SWORD_TEXTURES / "FabricLeatherBlack001_COL_4K.jpg"
    for path in (metal_path, metal_roughness, metal_metalness, metal_normal, leather_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    def make(name, path, metallic, roughness, *, steel=False, steel_tint=None):
        mat = _principled(name, (1, 1, 1, 1), metallic, roughness)
        image = mat.node_tree.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(path), check_existing=True)
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = nodes.get("Principled BSDF")
        if steel:
            # The pale color map plus fixed 0.21 roughness clipped almost white
            # under the proof key light. Use the donor's real surface maps and
            # a modest neutral tint; retain silver rather than painting it gray.
            tint = nodes.new("ShaderNodeMixRGB")
            tint.blend_type = "MULTIPLY"
            tint.inputs[0].default_value = 1.0
            tint.inputs[2].default_value = steel_tint
            links.new(image.outputs["Color"], tint.inputs[1])
            links.new(tint.outputs[0], shader.inputs["Base Color"])
            rough = nodes.new("ShaderNodeTexImage")
            rough.image = bpy.data.images.load(str(metal_roughness), check_existing=True)
            rough.image.colorspace_settings.name = "Non-Color"
            links.new(rough.outputs["Color"], shader.inputs["Roughness"])
            metal = nodes.new("ShaderNodeTexImage")
            metal.image = bpy.data.images.load(str(metal_metalness), check_existing=True)
            metal.image.colorspace_settings.name = "Non-Color"
            links.new(metal.outputs["Color"], shader.inputs["Metallic"])
            normal = nodes.new("ShaderNodeTexImage")
            normal.image = bpy.data.images.load(str(metal_normal), check_existing=True)
            normal.image.colorspace_settings.name = "Non-Color"
            normal_map = nodes.new("ShaderNodeNormalMap")
            normal_map.inputs["Strength"].default_value = 0.40
            links.new(normal.outputs["Color"], normal_map.inputs["Color"])
            links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])
        else:
            links.new(image.outputs["Color"], shader.inputs["Base Color"])
        return mat

    return (make("MAA_ArmingSword_Steel", metal_path, 0.90, 0.21,
                 steel=True, steel_tint=(0.50, 0.54, 0.59, 1.0)),
            make("MAA_ArmingSword_LeatherGrip", leather_path, 0.02, 0.61),
            make("MAA_ArmingSword_ShadowSteel", metal_path, 0.90, 0.21,
                 steel=True, steel_tint=(0.27, 0.31, 0.36, 1.0)))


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
    steel, leather, shadow_steel = _sword_materials()
    meshes = []
    material_choices = {}
    shadow_blade_face_count = 0
    crossguard_geometry = None
    for index, (name, baked) in enumerate(geometry):
        for vert in baked.vertices:
            vert.co = (rotation @ (vert.co - origin)) * scale
        if name.startswith("Box1401"):
            # This donor mesh has three disconnected islands. The actual
            # crossbar is entirely above local Z=0; its two pommel islands
            # occupy Z=-17.29..-10.09. Increase only the crossbar's front-to-
            # back depth. The bar is quite thin along Z in each local cross-
            # section, despite its curved tips spanning over five Z units.
            # Push opposing Z-facing surfaces apart within the bar, tapering
            # to zero at the tips. The highest tip, blade, leather, and pommel
            # stay untouched, as does the approved scabbard hilt lift.
            baked.update()
            crossbar = [vert for vert in baked.vertices if vert.co.z > 0.0]
            pommel = [vert for vert in baked.vertices if vert.co.z <= 0.0]
            if len(crossbar) != 10352 or len(pommel) != 12322 or max(v.co.z for v in pommel) > -10.0:
                raise RuntimeError("Arming sword guard/pommel islands changed; refusing crossguard scaling")

            def bounds(vertices):
                return {"min": [min(v.co[i] for v in vertices) for i in range(3)],
                        "max": [max(v.co[i] for v in vertices) for i in range(3)]}

            before_crossbar = bounds(crossbar)
            before_pommel = bounds(pommel)
            center_band = [vert for vert in crossbar if abs(vert.co.x) < 2.0]
            before_center_band = bounds(center_band)
            normal_z = {vert.index: float(vert.normal.z) for vert in crossbar}
            y_center = (before_crossbar["min"][1] + before_crossbar["max"][1]) / 2
            for vert in crossbar:
                vert.co.y = y_center + (vert.co.y - y_center) * SWORD_CROSSGUARD_DEPTH_SCALE
                taper = max(0.0, min(1.0, (8.5 - abs(vert.co.x)) / 1.5))
                taper = taper * taper * (3.0 - 2.0 * taper)
                vert.co.z += SWORD_CROSSGUARD_Z_SURFACE_PUSH * normal_z[vert.index] * taper
            after_crossbar = bounds(crossbar)
            after_center_band = bounds(center_band)
            if bounds(pommel) != before_pommel:
                raise RuntimeError("Pommel moved while thickening crossguard")
            if abs((after_crossbar["max"][1] - after_crossbar["min"][1]) /
                   (before_crossbar["max"][1] - before_crossbar["min"][1]) -
                   SWORD_CROSSGUARD_DEPTH_SCALE) > 0.0001:
                raise RuntimeError("Crossguard depth scaling missed its target")
            if any(after_crossbar[edge][0] != before_crossbar[edge][0]
                   for edge in ("min", "max")):
                raise RuntimeError("Crossguard width moved while thickening its cross-section")
            if abs(after_crossbar["max"][2] - before_crossbar["max"][2]) > 0.0001:
                raise RuntimeError("Crossguard upper tip moved; sheathed hilt lift would change")
            crossguard_geometry = {"part": name, "crossguardVertexCount": len(crossbar),
                                   "pommelVertexCount": len(pommel),
                                   "depthScale": SWORD_CROSSGUARD_DEPTH_SCALE,
                                   "zFacingSurfacePush": SWORD_CROSSGUARD_Z_SURFACE_PUSH,
                                   "beforeCrossguardBounds": before_crossbar,
                                   "afterCrossguardBounds": after_crossbar,
                                   "beforeCenterBandBounds": before_center_band,
                                   "afterCenterBandBounds": after_center_band,
                                   "unchangedPommelBounds": before_pommel}
        baked.update()
        # FBX Box1399 is the short grip body. The long blade, wide crossguard,
        # pommel and end fitting are all steel. This fixed donor is hash-pinned
        # in the proof manifest; audit names to catch a changed import order.
        choice = leather if name.startswith("Box1399") else steel
        material_choices[name] = choice.name
        baked.materials.clear()
        baked.materials.append(choice)
        is_blade = name.startswith("Box1400")
        if is_blade:
            baked.materials.append(shadow_steel)
        for poly in baked.polygons:
            # The donor color map is almost flat. Its blade has two broad
            # bevel planes split along the ridge. Darken the plane sloping
            # away from the (-X) key, while the other bevel, edge, guard, and
            # pommel retain a brighter metal response. Both steel variants
            # retain all of the donor PBR maps.
            shadow_face = is_blade and poly.normal.x > 0.08 and abs(poly.normal.y) > 0.5
            poly.material_index = 1 if shadow_face else 0
            shadow_blade_face_count += int(shadow_face)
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
    if crossguard_geometry is None:
        raise RuntimeError("Arming sword crossguard part was not imported")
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
        "shadowBladeFaceCount": shadow_blade_face_count,
        "crossguardGeometry": crossguard_geometry,
    }
    return meshes, audit


def _elliptic_tube(name, profiles, wall, mat, *, sides=16):
    """One tapered, hollow sheath surface; each ring has independent X/Y fit.

    The scabbard mouth stays open around the blade. A profile is (Z, half X,
    half Y), ordered from tip to mouth; the inner wall follows at fixed depth.
    """
    vertices, faces = [], []
    count = len(profiles)
    if count < 2 or any(profiles[i][0] >= profiles[i + 1][0]
                        for i in range(count - 1)):
        raise ValueError("Sheath profiles must ascend from tip to mouth")
    if any(min(rx, ry) <= wall for _z, rx, ry in profiles):
        raise ValueError("Sheath wall exceeds a profile radius")
    for inner in (False, True):
        for z, rx, ry in profiles:
            if inner:
                rx, ry = rx - wall, ry - wall
            for j in range(sides):
                angle = 2 * math.pi * j / sides
                vertices.append((math.cos(angle) * rx, math.sin(angle) * ry, z))
    inner_start = count * sides
    for ring in range(count - 1):
        for j in range(sides):
            nxt = (j + 1) % sides
            outer0 = ring * sides + j
            outer1 = ring * sides + nxt
            inner0 = inner_start + outer0
            inner1 = inner_start + outer1
            faces.append((outer0, outer1, outer1 + sides, outer0 + sides))
            faces.append((inner0, inner0 + sides, inner1 + sides, inner1))
    for j in range(sides):
        nxt = (j + 1) % sides
        top = (count - 1) * sides
        faces.append((top + j, top + nxt,
                      inner_start + top + nxt, inner_start + top + j))
        faces.append((j, inner_start + j, inner_start + nxt, nxt))
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    mesh.update()
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _make_sheath(cavity_length: float, collar_top_z: float):
    leather = _principled("MAA_Sheath_DarkLeather", (0.075, 0.039, 0.022, 1), 0.0, 0.72)
    metal = _principled("MAA_Sheath_DarkSteelTrim", (0.12, 0.13, 0.14, 1), 0.52, 0.61)
    # Extend the main sheath along its blade axis to the blade shoulder. The
    # previous capped throat stopped 7.23 units too low; two rectangular
    # tongue meshes disguised the gap and looked like separate added blocks.
    # Independent X/Y radii fit the sword's rolled broad face without a large
    # square collar, and the interior stays open at the top.
    width = SWORD_EQUIPMENT_SCALE
    front = SHEATH_FRONT_WIDTH_SCALE
    profiles = [(-cavity_length, 1.05 * front * width, 1.10 * width),
                (-cavity_length + 6.0 * width, 1.45 * front * width, 1.40 * width),
                (-0.55 * cavity_length, 3.00 * front * width, 2.90 * width),
                (-12.0 * width, 3.70 * front * width, 3.60 * width),
                (-2.0 * width, 4.10 * front * width, 3.85 * width),
                (2.0 * width, 3.80 * front * width, 3.95 * width),
                (collar_top_z, SHEATH_MOUTH_OUTER_HALF_X * width, 4.00 * width)]
    main = _elliptic_tube("MAA_Sheath_ContinuousLeather", profiles,
                          SHEATH_MAIN_WALL * width, leather)
    # Thin flush rim, not a second capped solid sitting on the sheath.
    mouth = _elliptic_tube("MAA_Sheath_MouthRim",
                           [(collar_top_z - 0.9 * width,
                             3.38 * SHEATH_RIM_FRONT_WIDTH_SCALE * width, 4.18 * width),
                            (collar_top_z + 0.1 * width,
                             3.38 * SHEATH_RIM_FRONT_WIDTH_SCALE * width, 4.18 * width)],
                           0.36 * width, metal)
    # Two unobtrusive suspension straps run from under the waist belt to the
    # scabbard's upper body. The whole group follows the pelvis socket.
    hangers = []
    for label, y in (("Front", -2.4), ("Back", 2.4)):
        vertices, faces = [], []
        _append_strap_segment(vertices, faces,
                              Vector((-7.5, y, 10.0)), Vector((-0.7, y, -5.0)),
                              Vector((0, 1, 0)), 2.6, 0.9)
        mesh = bpy.data.meshes.new(f"MAA_Sheath_{label}HangerMesh")
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(leather)
        mesh.update()
        hanger = bpy.data.objects.new(f"MAA_Sheath_{label}Hanger", mesh)
        bpy.context.collection.objects.link(hanger)
        hangers.append(hanger)
    return [main, mouth, *hangers]


def _socket(rig, name: str) -> Matrix:
    bone = rig.pose.bones.get(name)
    if bone is None:
        raise KeyError(f"Missing SC2 prop socket {name}")
    return rig.matrix_world @ bone.matrix


def _fist_world(rig) -> Vector:
    """Use the actual hand bone: Prop2's rotation differs during attacks."""
    return _socket(rig, "Bip01 L Hand") @ SHIELD_GRIP_HAND_LOCAL


def _forearm_cuff_world(rig) -> Vector:
    """Skinned sleeve center measured in the left forearm bone's own axes."""
    return _socket(rig, "Bip01 L Forearm") @ SHIELD_FOREARM_CUFF_BONE_LOCAL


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
    """Fit an upright shield to the authored bent guard, once at bind time.

    Once calibrated, the fixed forearm-local matrix drives all actions. A
    block whose arm pose lays the shield flat must be fixed in the arm pose,
    never by separately rotating or translating the shield each frame.
    """
    elbow = rig.matrix_world @ rig.pose.bones["Bip01 L Forearm"].head
    wrist = _socket(rig, "Bip01 L Hand").translation
    fist = _fist_world(rig)
    rig_rotation = rig.matrix_world.to_quaternion().to_matrix()
    pitch = SHIELD_GUARD_PITCH_DEGREES
    yaw = SHIELD_GUARD_YAW_DEGREES
    roll = SHIELD_GUARD_ROLL_DEGREES
    pitch_radians, yaw_radians = map(math.radians, (pitch, yaw))
    # The forearm crosses the shield back nearly horizontally. The plate must
    # therefore be fitted upright independently of the forearm's long axis;
    # this orientation is then locked into one forearm-local mount.
    rotation = (rig_rotation
                @ Matrix.Rotation(math.radians(yaw), 3, "Z")
                @ Matrix.Rotation(pitch_radians, 3, "X")
                @ Matrix.Rotation(math.radians(roll), 3, "Y"))
    strap_point = Vector((0, shield_back_y + SHIELD_ARM_BACK_CLEARANCE,
                          SHIELD_ARM_ATTACH_LOCAL_Z))
    forearm_strap_target = _forearm_cuff_world(rig)
    center = forearm_strap_target - rotation @ strap_point
    world = Matrix.Translation(center) @ rotation.to_4x4()
    inverse = world.inverted()
    current_clearance = min((inverse @ point).y - shield_back_y
                            for point in (elbow, wrist, fist))
    forward_shift = max(0.0, SHIELD_MIN_ARM_BACK_CLEARANCE - current_clearance)
    if forward_shift:
        center -= rotation @ Vector((0, forward_shift, 0))
        world = Matrix.Translation(center) @ rotation.to_4x4()
    return world, forward_shift, pitch, yaw, roll


def _append_strap_segment(verts, faces, start: Vector, end: Vector,
                          width_direction: Vector, width: float, thickness: float):
    """Add a small solid leather band between two live attachment points."""
    along = (end - start).normalized()
    across = width_direction - along * width_direction.dot(along)
    if across.length < 1e-5:
        across = Vector((0, 0, 1)) - along * along.z
    across.normalize()
    normal = along.cross(across).normalized()
    first = len(verts)
    for center in (start, end):
        for cross_sign, depth_sign in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(tuple(center + across * (cross_sign * width / 2)
                               + normal * (depth_sign * thickness / 2)))
    faces.extend((tuple(first + i for i in (3, 2, 1, 0)),
                  tuple(first + i for i in (4, 5, 6, 7)),
                  tuple(first + i for i in (0, 1, 5, 4)),
                  tuple(first + i for i in (1, 2, 6, 5)),
                  tuple(first + i for i in (2, 3, 7, 6)),
                  tuple(first + i for i in (3, 0, 4, 7))))


def _forearm_strap_vertices(rig, shield_world: Matrix, shield_back_y: float):
    """Build a fixed arm cuff and distinct hand-gripped U-loop in shield space.

    The forearm slides through the upper cuff. The lower leather loop is fixed
    to the shield back at both ends and its crossbar enters the closed fist
    located from the neutral left-hand bone. The loop is not rebuilt per frame;
    the shield-bearing wrist is kept on this grip. Donor fingers are not
    independently rigged, so the bar intersects the palm by design.
    """
    inverse = shield_world.inverted()
    forearm_socket = _socket(rig, "Bip01 L Forearm")
    fist = inverse @ _fist_world(rig)
    along_world = forearm_socket.to_quaternion() @ Vector((1, 0, 0))
    along = (inverse.to_quaternion() @ along_world).normalized()
    side = Vector((1, 0, 0))
    side -= along * side.dot(along)
    if side.length < 1e-5:
        side = Vector((0, 0, 1)) - along * along.z
    side.normalize()
    toward_shield = along.cross(side).normalized()
    if toward_shield.y > 0:
        toward_shield = -toward_shield
    verts = []
    faces = []
    segments = 12
    cuff_radius = SHIELD_FOREARM_CUFF_RADIUS
    cuff_width = 7.0
    center = inverse @ _forearm_cuff_world(rig)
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
    # One short, broad leather bridge fixes the cuff to the wood backing.
    on_cuff = center + toward_shield * cuff_radius
    on_shield = Vector((center.x, shield_back_y + 0.55, center.z))
    _append_strap_segment(verts, faces, on_cuff, on_shield, along, 8.0, 1.5)

    # The second attachment is a real hand loop, not another arm cuff. Its
    # transverse bar passes through the fist/palm and both ends return to two
    # separate anchor points on the shield back. The rigid mount and wrist
    # constraint keep this one physical handle in the closed hand.
    grip_center = fist.copy()
    grip_center.y -= SHIELD_HAND_GRIP_FIST_OFFSET
    grip_left = grip_center - side * SHIELD_HAND_GRIP_HALF_WIDTH
    grip_right = grip_center + side * SHIELD_HAND_GRIP_HALF_WIDTH
    anchor_left = Vector((grip_left.x, shield_back_y + 0.55, grip_left.z))
    anchor_right = Vector((grip_right.x, shield_back_y + 0.55, grip_right.z))

    def curved_return(anchor, grip, outward):
        # A rounded leather U is easier to see and reads like the source
        # shield's broad molded loops, without their unusable high placement.
        points = [anchor.lerp(grip, step / 5)
                  + outward * (1.3 * math.sin(math.pi * step / 5))
                  for step in range(6)]
        for first, second in zip(points, points[1:]):
            _append_strap_segment(verts, faces, first, second,
                                  Vector((0, 0, 1)), 5.5, 1.6)

    curved_return(anchor_left, grip_left, -side)
    _append_strap_segment(verts, faces, grip_left, grip_right,
                          Vector((0, 0, 1)), 6.2, 2.0)
    curved_return(grip_right, anchor_right, side)
    return verts, faces


def _make_forearm_straps(rig, shield_world: Matrix, shield_back_y: float):
    vertices, faces = _forearm_strap_vertices(rig, shield_world, shield_back_y)
    mesh = bpy.data.meshes.new("MAA_Shield_ArmCuffAndHandGripMesh")
    mesh.from_pydata(vertices, [], faces)
    leather = _principled("MAA_Shield_TexturedBrownLeatherLoops",
                          (0.10, 0.055, 0.031, 1), 0.0, 0.75)
    noise = leather.node_tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 38
    noise.inputs["Detail"].default_value = 3
    ramp = leather.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.055, 0.028, 0.016, 1)
    ramp.color_ramp.elements[1].color = (0.13, 0.075, 0.043, 1)
    leather.node_tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    leather.node_tree.links.new(ramp.outputs["Color"],
                                leather.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])
    mesh.materials.append(leather)
    for polygon in list(mesh.polygons)[:12]:
        polygon.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new("MAA_Shield_ArmCuffAndHandGrip", mesh)
    bpy.context.collection.objects.link(obj)
    # Soften the proof leather's rectangular edges without baking the mesh.
    # Fixed topology makes the handle remain rigid with the shell.
    bevel = obj.modifiers.new("MAA_LeatherLoopSoftEdges", "BEVEL")
    bevel.width = 0.55
    bevel.segments = 2
    bevel.limit_method = "NONE"
    obj.matrix_world = shield_world
    return obj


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
    grip_parts = [(name, bounds) for name, bounds in sword_audit["partBounds"].items()
                  if name.startswith("Box1399")]
    if len(grip_parts) != 1:
        raise RuntimeError(f"Expected one leather sword grip, got {grip_parts}")
    grip_name, grip_bounds = grip_parts[0]
    drawn_grip_center_z = (grip_bounds["min"][2] + grip_bounds["max"][2]) / 2
    if not -10.0 < drawn_grip_center_z < -1.0:
        raise RuntimeError(f"Arming sword grip center is implausible: {drawn_grip_center_z}")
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
    blade_name, blade_bounds = max(
        sword_audit["partBounds"].items(),
        key=lambda item: item[1]["max"][2] - item[1]["min"][2],
    )
    guard_fit_reference_z = 1.5
    hilt_lift = (max(7.0, guard_high_z + guard_fit_reference_z + SWORD_GUARD_MOUTH_CLEARANCE)
                 + SWORD_SHEATH_EXTRA_HILT_LIFT)
    blade_tip_z = sword_audit["normalizedBounds"]["max"][2]
    inserted_length = blade_tip_z - hilt_lift
    if inserted_length < 50:
        raise RuntimeError(f"Arming sword grip/guard fit is implausible: {sword_audit['partBounds']}")
    cavity_length = max(78.0, inserted_length + 5.0)
    blade_base_z = hilt_lift - blade_bounds["min"][2]
    # A small visible guard-to-rim gap keeps the sword from looking buried.
    # Cover the blade shoulder by 0.10 units rather than lifting the whole
    # mouth with the hilt; the contiguous leather shell still hides the blade.
    collar_top_z = blade_base_z + 0.10
    rolled_blade_half_width_y = max(abs(blade_bounds["min"][0]),
                                    abs(blade_bounds["max"][0]))
    rolled_blade_half_thickness_x = max(abs(blade_bounds["min"][1]),
                                        abs(blade_bounds["max"][1]))
    mouth_depth = (4.00 - 0.55) * SWORD_EQUIPMENT_SCALE
    mouth_width = (SHEATH_MOUTH_OUTER_HALF_X - SHEATH_MAIN_WALL) * SWORD_EQUIPMENT_SCALE
    if mouth_depth < rolled_blade_half_width_y + 0.25:
        raise RuntimeError("Continuous scabbard mouth is too shallow for the rolled blade")
    if mouth_width < rolled_blade_half_thickness_x + 0.25:
        raise RuntimeError("Continuous scabbard mouth is too narrow for the rolled blade")
    sheath = _group("MAA_Sheath", _make_sheath(cavity_length, collar_top_z))
    bpy.context.view_layer.update()

    right = _socket(rig, "Bip01 Prop1").translation
    left = _socket(rig, "Bip01 Prop2").translation
    pelvis = _socket(rig, "Bip01 Pelvis").translation
    offsets = {}
    # Calibrate each rigid prop in world/model axes at the current idle frame,
    # then retain that offset relative to its animated socket on later frames.
    spear_world = Matrix.Translation(right) @ Matrix.Rotation(math.radians(13), 4, "X")
    _position(spear, spear_world, rig, "Bip01 Prop1", offsets)
    # The donor FBX normalization leaves Z=0 just below the crossguard, while
    # the leather grip occupies negative Z. Seat the leather's midpoint at
    # Prop1, then roll around the sword's own long axis so its broad face and
    # crossguard match the right-hand grasp. This affects only the drawn copy;
    # the sheathed sword keeps its previously fitted mouth and insertion.
    baseline_sword_world = (Matrix.Translation(right)
                            @ Matrix.Rotation(math.radians(43), 4, "X"))
    sword_world = (baseline_sword_world
                   @ Matrix.Translation((0, 0, -drawn_grip_center_z))
                   @ Matrix.Rotation(math.radians(SWORD_DRAW_AXIAL_ROTATION_DEGREES), 4, "Z"))
    _position(sword, sword_world, rig, "Bip01 Prop1", offsets)
    baseline_sword_offset = (_socket(rig, "Bip01 Prop1").inverted()
                             @ baseline_sword_world)
    grip_center_world = sword_world @ Vector((0, 0, drawn_grip_center_z))
    grip_to_socket = (grip_center_world - right).length
    if grip_to_socket > 0.001:
        raise RuntimeError(f"Drawn sword grip missed right-hand socket by {grip_to_socket}")
    # Kite face is model -Y and the back/straps sit on +Y. Calibrate the shell
    # and its cuff/handle together at the bent guard; all later motion is rigid.
    shield_back_y = _local_bounds(shield)["max"][1]
    shield_world, shield_forward_shift, shield_pitch, shield_yaw, shield_roll = _shield_world(rig, shield_back_y)
    shield.matrix_world = shield_world
    shield_straps = _make_forearm_straps(rig, shield_world, shield_back_y)
    # The cuff, grip loop, and wooden shell share one immutable forearm-local
    # mounting offset. An action may bend the arm but cannot leave the shield
    # behind or stretch leather straps to conceal a socket mismatch.
    shield_forearm_offset = _socket(rig, "Bip01 L Forearm").inverted() @ shield_world
    forearm_to_hand_grip = (rig.pose.bones["Bip01 L Forearm"].matrix.inverted()
                            @ rig.pose.bones["Bip01 L Hand"].matrix)
    hand_to_prop2_grip = (rig.pose.bones["Bip01 L Hand"].matrix.inverted()
                          @ rig.pose.bones["Bip01 Prop2"].matrix)
    shield_fist_local_at_bind = shield_world.inverted() @ _fist_world(rig)
    shield_cuff_local_at_bind = shield_world.inverted() @ _forearm_cuff_world(rig)
    # Wear the scabbard on the character's anatomical left (+X). The native
    # bind mesh left flank is X≈20..30 and Y≈-2.4..+5.5 at this height; the
    # mouth touches it at (+28,+4); a small outward slant and backward rake
    # keep the long tip beside the leg without cutting through its skin.
    hip = Vector((28, 4, SHEATH_TOP_Z))
    sheath_world = (Matrix.Translation(hip)
                    @ Matrix.Rotation(math.radians(SHEATH_BACKWARD_ANGLE_DEGREES), 4, "X")
                    @ Matrix.Rotation(math.radians(-SHEATH_ANGLE_DEGREES), 4, "Y"))
    _position(sheath, sheath_world, rig, "Bip01 Pelvis", offsets)
    # Source blade points +Z. Raise the hilt until the widest guard geometry
    # clears the top fitting, turn the blade down the angled cavity, then roll
    # it 90 degrees about that same long axis. Rolling changes the blade's
    # broad face and guard orientation without changing their insertion depth.
    sheathed_world = (sheath_world @ Matrix.Translation((0, 0, hilt_lift))
                      @ Matrix.Rotation(math.pi, 4, "X")
                      @ Matrix.Rotation(math.radians(SWORD_SHEATH_AXIAL_ROTATION_DEGREES), 4, "Z"))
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
        "_drawn_sword_baseline_offset": baseline_sword_offset,
        "_shield_back_y": shield_back_y,
        "_shield_last_forward_shift": shield_forward_shift,
        "_shield_last_pitch": shield_pitch,
        "_shield_last_yaw": shield_yaw,
        "_shield_last_roll": shield_roll,
        "_shield_forearm_offset": shield_forearm_offset,
        "_forearm_to_hand_grip": forearm_to_hand_grip,
        "_hand_to_prop2_grip": hand_to_prop2_grip,
        "_shield_fist_local_at_bind": shield_fist_local_at_bind,
        "_shield_cuff_local_at_bind": shield_cuff_local_at_bind,
        "_audit": {"sword": sword_audit,
                   "drawnSwordFit": {"gripPart": grip_name,
                                     "leatherGripLocalZ": list((grip_bounds["min"][2],
                                                                 grip_bounds["max"][2])),
                                     "gripCenterLocalZ": drawn_grip_center_z,
                                     "gripCenterToProp1Units": grip_to_socket,
                                     "pitchDegrees": 43.0,
                                     "baselineAxialRotationDegrees": 0.0,
                                     "axialRotationDegrees": SWORD_DRAW_AXIAL_ROTATION_DEGREES,
                                     "mount": "right-hand Prop1 socket; leather grip midpoint"},
                   "sheathFit": {"guardPart": guard_name,
                                 "bladePart": blade_name,
                                 "guardHighZ": guard_high_z,
                                 "guardFitReferenceZ": guard_fit_reference_z,
                                 "hiltLift": hilt_lift,
                                 "extraHiltLiftUnits": SWORD_SHEATH_EXTRA_HILT_LIFT,
                                 "guardNeckVerticalOverlapUnits": (collar_top_z -
                                                                    (hilt_lift - guard_high_z)),
                                 "bladeTipFromGrip": blade_tip_z,
                                 "bladeInsertedLength": inserted_length,
                                 "cavityLength": cavity_length,
                                 "tipClearanceInsideCavity": cavity_length - inserted_length,
                                 "bladeShoulderZ": blade_base_z,
                                 "collarTopZ": collar_top_z,
                                 "mouthCoversBladeShoulderBy": collar_top_z - blade_base_z,
                                 "swordAxialRotationDegrees": SWORD_SHEATH_AXIAL_ROTATION_DEGREES,
                                 "rolledBladeHalfWidthAlongY": rolled_blade_half_width_y,
                                 "rolledBladeHalfThicknessAlongX": rolled_blade_half_thickness_x,
                                 "mouthInnerHalfDepthY": mouth_depth,
                                 "mouthInnerHalfWidthX": mouth_width,
                                 "mouthDepthMargin": mouth_depth - rolled_blade_half_width_y,
                                 "mouthWidthMargin": mouth_width - rolled_blade_half_thickness_x,
                                 "continuousOpenMouth": True,
                                 "separateTonguesOrUpperBand": False,
                                 "hipAngleDegrees": -SHEATH_ANGLE_DEGREES,
                                 "backwardAngleDegrees": SHEATH_BACKWARD_ANGLE_DEGREES,
                                 "hiltUpAxisWorld": list(sheath_world.to_3x3() @ Vector((0, 0, 1))),
                                 "beltHangerCount": 2,
                                 "hipWorld": list(hip)},
                   "sourceFiles": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (SPEAR_JSON, SHIELD_OBJ, SHIELD_BASE, SHIELD_MASK,
                                                SWORD_FBX,
                                                SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_COL_4K_M.jpg",
                                                SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_ROUGHNES.jpg",
                                                SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_METALNES.jpg",
                                                SWORD_TEXTURES / "MetalStainlessSteelBrushedWorn004_NRM16_4K.jpg")},
                   "geometryBounds": {"spear": _local_bounds(spear),
                                      "shield": _local_bounds(shield),
                                      "sword": _local_bounds(sword),
                                      "sheath": _local_bounds(sheath)},
                   "shieldFitPolicy": {"guardPitchDegrees": SHIELD_GUARD_PITCH_DEGREES,
                                       "guardYawDegrees": SHIELD_GUARD_YAW_DEGREES,
                                       "guardRollDegrees": SHIELD_GUARD_ROLL_DEGREES,
                                       "armBackClearanceAtStrap": SHIELD_ARM_BACK_CLEARANCE,
                                       "minimumArmBackClearance": SHIELD_MIN_ARM_BACK_CLEARANCE,
                                       "strapLocalZ": SHIELD_ARM_ATTACH_LOCAL_Z,
                                       "leatherCuffCount": 1,
                                       "handGripLoopCount": 1,
                                       "handGripHalfWidth": SHIELD_HAND_GRIP_HALF_WIDTH,
                                       "handGripBarCenterToFist": SHIELD_HAND_GRIP_FIST_OFFSET,
                                       "gripHandBoneLocal": list(SHIELD_GRIP_HAND_LOCAL),
                                       "forearmCuffRadius": SHIELD_FOREARM_CUFF_RADIUS,
                                       "forearmCuffBoneLocal": list(SHIELD_FOREARM_CUFF_BONE_LOCAL),
                                       "mount": "fixed left-forearm-local shell and straps after bent-guard calibration",
                                       "handGrip": "fixed hand-to-forearm wrist orientation while shield equipped"},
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
    """Apply socket props and one rigid left-forearm shield mount."""
    # Keep the closed left fist on its fixed shield-back grip. Donor clips may
    # articulate the wrist independently; that motion would let the hand slip
    # out of a rigid shield handle during the walk/attack.
    forearm = rig.pose.bones["Bip01 L Forearm"]
    hand = rig.pose.bones["Bip01 L Hand"]
    hand.matrix = forearm.matrix @ props["_forearm_to_hand_grip"]
    rig.pose.bones["Bip01 Prop2"].matrix = hand.matrix @ props["_hand_to_prop2_grip"]
    bpy.context.view_layer.update()
    for root_name, (bone, offset) in props["_offsets"].items():
        bpy.data.objects[root_name].matrix_world = _socket(rig, bone) @ offset
    shield_world = _socket(rig, "Bip01 L Forearm") @ props["_shield_forearm_offset"]
    props["_roots"]["shield"].matrix_world = shield_world
    props["_roots"]["shield_straps"].matrix_world = shield_world
    props["_shield_last_forward_shift"] = 0.0
    bpy.context.view_layer.update()


def audit_props(props):
    """JSON-serializable source and geometry fit report for the proof manifest."""
    return props["_audit"].copy()


def audit_drawn_sword_grip(props, rig, body):
    """Measure the leather handle against the deformed right-hand skin.

    The original transform is reconstructed from its idle socket offset, so
    both measurements use the same animated pose and the same sword geometry.
    This is a fit metric for proof frames, not a gameplay collision test.
    """
    grip = props["_audit"]["drawnSwordFit"]
    low_z, high_z = grip["leatherGripLocalZ"]
    center_z = grip["gripCenterLocalZ"]
    socket = _socket(rig, "Bip01 Prop1")
    candidate = props["_roots"]["sword"].matrix_world
    baseline = socket @ props["_drawn_sword_baseline_offset"]
    hand_group = body.vertex_groups["Bip01 R Hand"].index
    hand_indices = [vertex.index for vertex in body.data.vertices
                    if any(group.group == hand_group and group.weight >= 0.9
                           for group in vertex.groups)]
    if len(hand_indices) < 50:
        raise RuntimeError(f"Too few right-hand skin vertices: {len(hand_indices)}")
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        skin = [body.matrix_world @ mesh.vertices[index].co for index in hand_indices]
    finally:
        evaluated.to_mesh_clear()
    skin_centroid = sum(skin, Vector((0, 0, 0))) / len(skin)

    def measure(world):
        low = world @ Vector((0, 0, low_z))
        high = world @ Vector((0, 0, high_z))
        center = world @ Vector((0, 0, center_z))
        line = high - low
        length_sq = line.length_squared
        distances = []
        for point in skin:
            fraction = max(0.0, min(1.0, (point - low).dot(line) / length_sq))
            distances.append((point - (low + fraction * line)).length)
        return {"gripCenterToProp1Units": float((center - socket.translation).length),
                "gripCenterToHandSkinCentroidUnits": float((center - skin_centroid).length),
                "nearestHandSkinToGripAxisUnits": float(min(distances))}

    return {"handSkinVertexCount": len(skin),
            "handSkinCentroidToProp1Units": float((skin_centroid - socket.translation).length),
            "baseline": {"axialRotationDegrees": 0.0, **measure(baseline)},
            "candidate": {"axialRotationDegrees": SWORD_DRAW_AXIAL_ROTATION_DEGREES,
                          **measure(candidate)}}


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
    rotation = root.matrix_world.to_quaternion()
    world_up = rotation @ Vector((0, 0, 1))
    world_face = rotation @ Vector((0, -1, 0))
    elbow = rig.matrix_world @ rig.pose.bones["Bip01 L Forearm"].head
    wrist = _socket(rig, "Bip01 L Hand").translation
    fist_local = inverse @ _fist_world(rig)
    cuff_local = inverse @ _forearm_cuff_world(rig)
    samples = []
    for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
        point = elbow.lerp(wrist, fraction)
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
            "maximumForearmCenterlineBehindBack": max(s["centerlineBehindBack"] for s in samples),
            "fistCenterShieldLocal": [round(float(v), 4) for v in fist_local],
            "cuffCenterShieldLocal": [round(float(v), 4) for v in cuff_local],
            "cuffMountDrift": float((cuff_local - props["_shield_cuff_local_at_bind"]).length),
            "fistGripDrift": float((fist_local - props["_shield_fist_local_at_bind"]).length),
            "fistCenterlineBehindBack": float(fist_local.y - back_y),
            "fistRadiusAllowance": 5.0,
            "fistClearanceBehindBack": float(fist_local.y - back_y - 5.0),
            "forwardSafetyShift": props["_shield_last_forward_shift"],
            "tiltFromVerticalDegrees": math.degrees(math.acos(max(-1.0, min(1.0, world_up.z)))),
            "upWorld": [round(float(v), 4) for v in world_up],
            "faceNormalWorld": [round(float(v), 4) for v in world_face],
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
