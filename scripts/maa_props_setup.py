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

# Model units: SC2 man_of_arms.high.model measures Z=0..221. Imported shield
# measures source Y=-4.87..5.62, so ×8 yields 84 high and 33 wide. The sword
# is normalized to 87 total units; its ~70-unit blade fits the 76-unit sheath.
SHIELD_SCALE = 8.0
SWORD_LENGTH = 87.0
SHEATH_TOP_Z = 135.0
SHEATH_BOTTOM_Z = 61.0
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
    audit = {
        "sourceBounds": {"min": lows, "max": highs},
        "longAxis": "XYZ"[axis], "hiltAtLowEnd": hilt_low,
        "endWidths": {"low": width(lo_end), "high": width(hi_end)},
        "scale": scale, "totalLengthTarget": SWORD_LENGTH,
        "normalizedBounds": {"min": [min(p[i] for p in normalized) for i in range(3)],
                             "max": [max(p[i] for p in normalized) for i in range(3)]},
        "parts": [name for name, _ in geometry],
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


def _make_sheath():
    leather = _principled("MAA_Sheath_DarkLeather", (0.075, 0.039, 0.022, 1), 0.0, 0.72)
    metal = _principled("MAA_Sheath_BurnishedBrass", (0.37, 0.29, 0.15, 1), 0.75, 0.33)
    # Local origin = scabbard throat. Its blade cavity is 74 model units long.
    # In the first light pass its ~3.7-unit deep side silhouette read as a
    # flat stick. The 8.2-unit top width / ~5.7-unit depth below is midway
    # between that and the rejected broad ~11.4-unit early sheath.
    main = _frustum("MAA_Sheath", -74, -2, 1.05, 4.10, leather,
                    sides=12, depth_ratio=0.70)
    mouth = _frustum("MAA_Sheath_Throat", -3, 1.5, 4.25, 4.45, metal,
                     sides=12, depth_ratio=0.70)
    upper_band = _frustum("MAA_Sheath_UpperBand", -12, -9, 3.75, 3.85, metal,
                          sides=12, depth_ratio=0.70)
    chape = _frustum("MAA_Sheath_Chape", -75, -68, 1.1, 1.5, metal,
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
    sheath = _group("MAA_Sheath", _make_sheath())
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
    # Kite face is model -Y. The center is close to the left fist, but its
    # rotation follows the forearm rather than the much twitchier wrist socket.
    # This behaves like a forearm strap with a fist grip in all donor attacks.
    shield_world = Matrix.Translation(left + Vector((0, -3, -5))) @ Matrix.Rotation(math.radians(-12), 4, "Z")
    _position(shield, shield_world, rig, "Bip01 L Forearm", offsets)
    # Hip prop was measured from the donor body at X 16.75..26.89,
    # Z 107.14..137.38. Keep the new scabbard just to its outside.
    # Four units farther forward (-Y) narrows the measured 26.18-unit
    # sheathing contact gap without moving the hilt to the shield edge.
    hip = Vector((27, -14, SHEATH_TOP_Z))
    sheath_world = Matrix.Translation(hip) @ Matrix.Rotation(math.radians(-4), 4, "Y")
    _position(sheath, sheath_world, rig, "Bip01 Pelvis", offsets)
    # Source blade points +Z. In the scabbard it points downward.
    sheathed_world = sheath_world @ Matrix.Rotation(math.pi, 4, "X")
    _position(sheathed, sheathed_world, rig, "Bip01 Pelvis", offsets)
    bpy.context.view_layer.update()
    props = {
        "spear": [spear, *spear.children],
        "shield": [shield, *shield.children],
        "sword": [sword, *sword.children],
        "sheathed_sword": [sheathed, *sheathed.children],
        "sheath": [sheath, *sheath.children],
        "_roots": {"spear": spear, "shield": shield, "sword": sword,
                   "sheathed_sword": sheathed, "sheath": sheath},
        "_offsets": offsets,
        "_audit": {"sword": sword_audit,
                   "sourceFiles": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in (SPEAR_JSON, SHIELD_OBJ, SHIELD_BASE, SHIELD_MASK, SWORD_FBX)},
                   "geometryBounds": {"spear": _local_bounds(spear),
                                      "shield": _local_bounds(shield),
                                      "sword": _local_bounds(sword),
                                      "sheath": _local_bounds(sheath)},
                   "rightSocket": list(right), "leftSocket": list(left), "pelvisSocket": list(pelvis)},
    }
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
    """Apply exact current Prop1/Prop2/pelvis transforms after frame_set()."""
    for root_name, (bone, offset) in props["_offsets"].items():
        bpy.data.objects[root_name].matrix_world = _socket(rig, bone) @ offset
    bpy.context.view_layer.update()


def audit_props(props):
    """JSON-serializable source and geometry fit report for the proof manifest."""
    return props["_audit"].copy()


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
