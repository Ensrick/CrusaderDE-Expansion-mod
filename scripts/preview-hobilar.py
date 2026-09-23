"""Render a candidate Stronghold 2 Hobilar still, without installing game assets.

Run with Blender 5.2 in background mode (see printed command in README/guide).
The local donor GR2s and importer under output/ are intentionally not distributed.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
ADDON_ROOT = ROOT / "output" / "hobilar-gr2-importer"
SH2_ROOT = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2")
OUTPUT_ROOT = ROOT / "output" / "sh2-hobilar" / "candidates"
TEXTURE = ROOT / "output" / "sh2-hobilar" / "light_cavalry-white-teamcross-v2.png"
MASK = ROOT / "output" / "sh2-hobilar" / "light_cavalry-white-teamcross-v2-mask.png"


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--name", default="hobilar-white-cross-preview")
    p.add_argument("--angle", type=float, default=30.0)
    p.add_argument("--rotation", type=float, default=20.0)
    p.add_argument("--team", choices=("neutral", "red", "blue", "yellow"), default="red")
    p.add_argument("--texture", type=Path, default=TEXTURE)
    p.add_argument("--mask", type=Path, default=MASK)
    p.add_argument("--frame", type=int, default=12)
    p.add_argument("--size", type=int, default=768)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--exposure", type=float, default=0.0, help="Preview-only exposure, in stops")
    p.add_argument("--no-animation", action="store_true")
    p.add_argument("--no-flip-v", action="store_true", help="Test native GR2 V without importer flip")
    p.add_argument("--rider-only", action="store_true")
    p.add_argument("--include-equipment", action="store_true", help="Equipment is not mounted to hand bones yet")
    p.add_argument("--back-crossless-preview", action="store_true", help="Use a separate back-torso material that neutralizes red paint")
    p.add_argument("--front-team-only", action="store_true", help="Apply the UV team mask only to front torso faces")
    p.add_argument("--render-team-mask", action="store_true", help="Also render a Raw DE team-selection proof image")
    return p.parse_args(argv)


def import_gr2(path: Path, animation: Path | None = None, flip_v: bool = True) -> list[bpy.types.Object]:
    if not path.is_file():
        raise FileNotFoundError(path)
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path),
        animation_filepath=str(animation) if animation else "",
        scale=1.0,
        max_meshes=64,
        load_textures=True,
        flip_uv_v=flip_v,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Import failed: {path}: {result}")
    return [obj for obj in bpy.data.objects if obj not in before]


def local_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for obj in objects if obj.type == "MESH" for corner in obj.bound_box]
    return (Vector(tuple(min(v[i] for v in corners) for i in range(3))), Vector(tuple(max(v[i] for v in corners) for i in range(3))))


def make_team_texture(texture: Path, mask: Path, team: str, render_mask: bool = False) -> Path:
    if not texture.is_file():
        raise FileNotFoundError(f"Recoloured candidate texture has not been authored: {texture}")
    if (team != "neutral" or render_mask) and not mask.is_file():
        raise FileNotFoundError(f"Cross mask has not been authored: {mask}")
    return texture


def back_crossless_material(image: bpy.types.Image) -> bpy.types.Material:
    """Neutralize saturated red on the back torso, retaining its fold shading.

    This is a preview shader, not an edit to the artist's atlas. A separate
    clean back texture would be preferable for production sprite rendering.
    """
    material = bpy.data.materials.new("HobilarBackTorsoNoCrossPreview")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    color = nodes.new("ShaderNodeTexImage")
    color.image = image
    split = nodes.new("ShaderNodeSeparateColor")
    split.mode = "RGB"
    links.new(color.outputs["Color"], split.inputs["Color"])
    other = nodes.new("ShaderNodeMath")
    other.operation = "MAXIMUM"
    links.new(split.outputs["Green"], other.inputs[0])
    links.new(split.outputs["Blue"], other.inputs[1])
    excess = nodes.new("ShaderNodeMath")
    excess.operation = "SUBTRACT"
    links.new(split.outputs["Red"], excess.inputs[0])
    links.new(other.outputs[0], excess.inputs[1])
    select = nodes.new("ShaderNodeMapRange")
    select.clamp = True
    select.inputs["From Min"].default_value = 0.055
    select.inputs["From Max"].default_value = 0.13
    links.new(excess.outputs[0], select.inputs["Value"])
    value = nodes.new("ShaderNodeMapRange")
    value.clamp = True
    value.inputs["From Min"].default_value = 0.04
    value.inputs["From Max"].default_value = 0.58
    value.inputs["To Min"].default_value = 0.36
    value.inputs["To Max"].default_value = 0.88
    links.new(split.outputs["Red"], value.inputs["Value"])
    neutral = nodes.new("ShaderNodeCombineColor")
    neutral.mode = "RGB"
    for channel in ("Red", "Green", "Blue"):
        links.new(value.outputs["Result"], neutral.inputs[channel])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MIX"
    links.new(select.outputs["Result"], mix.inputs[0])
    links.new(color.outputs["Color"], mix.inputs[1])
    links.new(neutral.outputs["Color"], mix.inputs[2])
    links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def plain_rider_material(image: bpy.types.Image) -> bpy.types.Material:
    material = bpy.data.materials.new("HobilarPlainBackTorsoPreview")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    color = nodes.new("ShaderNodeTexImage")
    color.image = image
    material.node_tree.links.new(color.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return material


def emission_mask_material(name: str, mask_image: bpy.types.Image | None = None) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    links = material.node_tree.links
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0, 0, 0, 1)
    if mask_image is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = mask_image
        combined = nodes.new("ShaderNodeCombineColor")
        combined.mode = "RGB"
        links.new(tex.outputs["Color"], combined.inputs["Red"])
        links.new(combined.outputs["Color"], emission.inputs["Color"])
    output = nodes.new("ShaderNodeOutputMaterial")
    links.new(emission.outputs[0], output.inputs["Surface"])
    return material


def assign_team_mask_materials(rider: list[bpy.types.Object], others: list[bpy.types.Object], mask_path: Path) -> None:
    image = bpy.data.images.load(str(mask_path), check_existing=True)
    image.alpha_mode = "CHANNEL_PACKED"
    image.colorspace_settings.name = "Non-Color"
    black = emission_mask_material("HobilarMaskZero")
    cross = emission_mask_material("HobilarMaskFrontCross", image)
    for obj in rider:
        if obj.type != "MESH":
            continue
        uv = obj.data.uv_layers.active
        if uv is None:
            raise RuntimeError(f"No UV layer on rider {obj.name}")
        obj.data.materials.clear()
        obj.data.materials.append(black)
        obj.data.materials.append(cross)
        selected_faces = 0
        for polygon in obj.data.polygons:
            u = sum(uv.data[i].uv.x for i in polygon.loop_indices) / len(polygon.loop_indices)
            v = sum(uv.data[i].uv.y for i in polygon.loop_indices) / len(polygon.loop_indices)
            front_torso = polygon.normal.y <= 0.05 and u > 0.49 and v > 0.41
            polygon.material_index = int(front_torso)
            selected_faces += int(front_torso)
        print("HOBILAR_MASK_FRONT_FACES=" + json.dumps({"mesh": obj.name, "count": selected_faces}))
    for obj in others:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(black)
            for polygon in obj.data.polygons:
                polygon.material_index = 0


def override_rider_texture(objects: list[bpy.types.Object], path: Path, mask_path: Path, team: str, back_crossless: bool = False, front_team_only: bool = False) -> list[str]:
    image = bpy.data.images.load(str(path), check_existing=True)
    # The SH2 diffuse alpha is packed specular data, not opacity. Blender must
    # not premultiply RGB by it (white coat has alpha=0). Team tint is separate.
    image.alpha_mode = "CHANNEL_PACKED"
    mask_image = bpy.data.images.load(str(mask_path), check_existing=True) if team != "neutral" else None
    if mask_image is not None:
        mask_image.alpha_mode = "CHANNEL_PACKED"
    back_material = back_crossless_material(image) if back_crossless else None
    plain_material = plain_rider_material(image) if front_team_only else None
    changed = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        material = bpy.data.materials.new("HobilarWhiteTabardTeamCrossPreview")
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        color_node = nodes.new("ShaderNodeTexImage")
        color_node.image = image
        if mask_image is None:
            links.new(color_node.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            mask_node = nodes.new("ShaderNodeTexImage")
            mask_node.image = mask_image
            mask_node.label = "Cross team mask preview only"
            tint = nodes.new("ShaderNodeMixRGB")
            tint.blend_type = "MIX"
            tint.inputs[1].default_value = (1, 1, 1, 1)
            palette = {
                "red": (0.800, 0.109, 0.219, 1),
                "blue": (0.058, 0.572, 0.831, 1),
                "yellow": (0.93, 0.72, 0.11, 1),
            }
            tint.inputs[2].default_value = palette[team]
            multiply = nodes.new("ShaderNodeMixRGB")
            multiply.blend_type = "MULTIPLY"
            multiply.inputs[0].default_value = 1.0
            links.new(mask_node.outputs["Color"], tint.inputs[0])
            links.new(color_node.outputs["Color"], multiply.inputs[1])
            links.new(tint.outputs["Color"], multiply.inputs[2])
            links.new(multiply.outputs["Color"], bsdf.inputs["Base Color"])
        if obj.data.materials:
            for index in range(len(obj.data.materials)):
                obj.data.materials[index] = plain_material or material
        else:
            obj.data.materials.append(plain_material or material)
        if front_team_only:
            uv = obj.data.uv_layers.active
            if uv is None:
                raise RuntimeError(f"No rider UV layer on {obj.name}")
            front_index = len(obj.data.materials)
            obj.data.materials.append(material)
            count = 0
            for polygon in obj.data.polygons:
                u = sum(uv.data[i].uv.x for i in polygon.loop_indices) / len(polygon.loop_indices)
                v = sum(uv.data[i].uv.y for i in polygon.loop_indices) / len(polygon.loop_indices)
                front_torso = polygon.normal.y <= 0.05 and u > 0.49 and v > 0.41
                if front_torso:
                    polygon.material_index = front_index
                    count += 1
            print("HOBILAR_FRONT_TEAM_FACES=" + json.dumps({"mesh": obj.name, "count": count}))
        if back_material is not None:
            uv = obj.data.uv_layers.active
            if uv is None:
                raise RuntimeError(f"No rider UV layer on {obj.name}")
            back_index = len(obj.data.materials)
            obj.data.materials.append(back_material)
            count = 0
            for polygon in obj.data.polygons:
                u = sum(uv.data[i].uv.x for i in polygon.loop_indices) / len(polygon.loop_indices)
                v = sum(uv.data[i].uv.y for i in polygon.loop_indices) / len(polygon.loop_indices)
                # The chest island is at x=126..255, y=0..151 in the 256 px
                # atlas. Importer-flipped Blender UV has V=1 at image top.
                if polygon.normal.y > 0.05 and u > 0.49 and v > 0.41:
                    polygon.material_index = back_index
                    count += 1
            print("HOBILAR_BACK_CROSSLESS_FACES=" + json.dumps({"mesh": obj.name, "count": count}))
        changed.append(obj.name)
    return changed


def assign_basic_texture(objects: list[bpy.types.Object], path: Path, name: str) -> None:
    image = bpy.data.images.load(str(path), check_existing=True)
    image.alpha_mode = "CHANNEL_PACKED"
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tex = material.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    material.node_tree.links.new(tex.outputs["Color"], material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    for obj in objects:
        if obj.type == "MESH":
            if obj.data.materials:
                for index in range(len(obj.data.materials)):
                    obj.data.materials[index] = material
            else:
                obj.data.materials.append(material)


def point(obj: bpy.types.Object, target: Vector) -> None:
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    opt = args()
    if opt.back_crossless_preview and opt.team != "neutral":
        raise ValueError("--back-crossless-preview currently requires --team neutral")
    if opt.front_team_only and (opt.team == "neutral" or opt.back_crossless_preview):
        raise ValueError("--front-team-only requires a palette team and no back-crossless preview")
    if not opt.name or not all(c.isalnum() or c in "-_" for c in opt.name):
        raise ValueError("--name must contain only letters, numbers, hyphens and underscores")
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_ROOT / f"{opt.name}-{opt.team}.png"
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite candidate: {out}")
    if str(ADDON_ROOT) not in sys.path:
        sys.path.insert(0, str(ADDON_ROOT))
    import io_scene_gr2  # type: ignore

    io_scene_gr2.register()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    models = SH2_ROOT / "meshes" / "units" / "models"
    animals = SH2_ROOT / "meshes" / "units" / "animals"
    anims = SH2_ROOT / "meshes" / "units" / "animations" / "soldier"
    rider = import_gr2(models / "light_cavalry.high.GR2", None if opt.no_animation else anims / "lc_idle_1.GR2", flip_v=not opt.no_flip_v)
    horse = import_gr2(animals / "horse_light_cavalry.GR2", None if opt.no_animation else animals / "horse_ha_idle_look.GR2", flip_v=not opt.no_flip_v)
    lance = import_gr2(models / "light_cavalry_lance.GR2", flip_v=not opt.no_flip_v)
    shield = import_gr2(models / "light_cavalry_shield.GR2", flip_v=not opt.no_flip_v)
    bpy.context.scene.frame_set(opt.frame)
    for obj in rider:
        if obj.type == "MESH":
            print("HOBILAR_RIDER_MATERIALS_BEFORE=" + json.dumps({"name": obj.name, "slots": [material.name if material else None for material in obj.data.materials], "counts": {str(index): sum(p.material_index == index for p in obj.data.polygons) for index in range(len(obj.data.materials))}}))
    texture_path = make_team_texture(opt.texture.resolve(), opt.mask.resolve(), opt.team, opt.render_team_mask)
    changed = override_rider_texture(rider, texture_path, opt.mask.resolve(), opt.team, opt.back_crossless_preview, opt.front_team_only)
    assign_basic_texture(horse, animals / "horse_light_cavalry.dds", "HobilarHorseNativeTexture")
    assign_basic_texture(lance + shield, models / "light_cavalry.dds", "HobilarEquipmentNativeTexture")
    for group in ((horse,) if opt.rider_only else ()) + ((lance, shield) if not opt.include_equipment else ()):
        for obj in group:
            obj.hide_render = True
    groups = {"rider": rider, "horse": horse, "lance": lance, "shield": shield}
    bounds = {name: [list(v) for v in local_bounds(group)] for name, group in groups.items()}
    print("HOBILAR_BOUNDS=" + json.dumps(bounds, sort_keys=True))
    for name, group in groups.items():
        for obj in group:
            if obj.type == "MESH":
                uv = obj.data.uv_layers.active
                uv_values = [tuple(d.uv) for d in uv.data] if uv else []
                print("HOBILAR_MESH=" + json.dumps({"group": name, "name": obj.name, "vertices": len(obj.data.vertices), "polygons": len(obj.data.polygons), "uv_loops": len(uv_values), "uv_min": [min(p[i] for p in uv_values) for i in range(2)] if uv_values else None, "uv_max": [max(p[i] for p in uv_values) for i in range(2)] if uv_values else None}))

    # The native GR2 files retain their own model-space offsets. Rotate all
    # components around a common origin so the rider and mount remain aligned.
    parent = bpy.data.objects.new("HobilarPreviewTurntable", None)
    bpy.context.collection.objects.link(parent)
    for group in groups.values():
        for obj in group:
            if obj.parent is None:
                obj.parent = parent
    parent.rotation_euler.z = math.radians(opt.rotation)
    bpy.context.view_layer.update()
    shown_groups = (rider,) if opt.rider_only else (rider, horse)
    all_meshes = [obj for group in shown_groups for obj in group if obj.type == "MESH"]
    bottom, top = local_bounds(all_meshes)
    center = (bottom + top) / 2.0
    span = top - bottom
    print("HOBILAR_COMBINED=" + json.dumps({"min": list(bottom), "max": list(top), "center": list(center), "span": list(span)}))

    scene = bpy.context.scene
    world = bpy.data.worlds.new("HobilarRangerMatchedWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.3, 0.3, 0.3, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
    scene.world = world
    for name, location, energy, size in (
        ("PreviewKey", (-195, -280, 615), 3_250_000, 160),
        ("PreviewFill", (260, -80, 300), 700_000, 400),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        data.energy = energy
        data.size = size
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        # Ranger's world-space lighting recipe is scaled to the model's native
        # unit system by the measured rider/horse total height.
        factor = max(span.z / 350.0, 0.001)
        light.location = center + Vector(location) * factor
        point(light, center)

    camera_data = bpy.data.cameras.new("HobilarOrtho30")
    camera = bpy.data.objects.new("HobilarOrtho30", camera_data)
    bpy.context.collection.objects.link(camera)
    angle = math.radians(opt.angle)
    distance = max(span.length * 2.5, 1.0)
    camera.location = center + Vector((0, -distance, distance * math.tan(angle)))
    point(camera, center)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = max(span.x, span.y * 0.9, span.z) * 1.32
    camera_data.clip_end = distance * 10
    scene.camera = camera

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = opt.samples
    scene.cycles.use_denoising = False
    scene.render.resolution_x = opt.size
    scene.render.resolution_y = opt.size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filter_size = 0.75
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = opt.exposure
    scene.view_settings.gamma = 1
    scene.render.filepath = str(out)
    scene.render.image_settings.compression = 15
    print("HOBILAR_PREVIEW=" + json.dumps({"output": str(out), "texture": str(texture_path), "mask": str(opt.mask.resolve()), "team": opt.team, "rotation": opt.rotation, "exposure": opt.exposure, "materials_replaced": changed, "bounds": bounds}))
    bpy.ops.render.render(write_still=True)
    if opt.render_team_mask:
        assign_team_mask_materials(rider, horse + lance + shield, opt.mask.resolve())
        scene.view_settings.look = "None"
        scene.view_settings.view_transform = "Raw"
        scene.render.filepath = str(out.with_name(out.stem + "_m.png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
