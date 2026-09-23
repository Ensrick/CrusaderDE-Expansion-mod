"""Render one real SH2 Hobilar pose and its front-cross/pennant DE mask proof.

This is an offline art proof, not a packed atlas or installed unit. The camera
uses the Ranger-approved 30-degree elevation and a 45-degree right-facing
turntable. All inputs and outputs stay local under ignored output/ paths.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("hobilar_preview_helpers", ROOT / "scripts/preview-hobilar.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402

PALETTE = {
    "neutral": (1, 1, 1, 1),
    "red": (0.800, 0.109, 0.219, 1),
    "blue": (0.058, 0.572, 0.831, 1),
    "yellow": (0.93, 0.72, 0.11, 1),
}


def options() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True, help="Fresh output stem; existing files are never overwritten")
    p.add_argument("--team", choices=tuple(PALETTE), required=True)
    p.add_argument("--frame", type=int, default=12)
    p.add_argument("--angle", type=float, default=30)
    p.add_argument("--rotation", type=float, default=45)
    p.add_argument("--size", type=int, default=768)
    p.add_argument("--samples", type=int, default=24)
    p.add_argument("--texture", type=Path, default=ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png")
    p.add_argument("--uv-mask", type=Path, default=ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = p.parse_args(argv)
    if not opt.name or not all(c.isalnum() or c in "-_" for c in opt.name):
        p.error("--name must contain only letters, digits, hyphens and underscores")
    if not 1 <= opt.frame <= 39 or not 8 <= opt.samples <= 128:
        p.error("idle proof frame must be 1..39 and samples 8..128")
    return opt


def cloth_material(team: str) -> bpy.types.Material:
    material = bpy.data.materials.new("HobilarTeamPennantPreview")
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    tint = PALETTE[team]
    bsdf.inputs["Base Color"].default_value = (0.86 * tint[0], 0.86 * tint[1], 0.83 * tint[2], 1)
    bsdf.inputs["Roughness"].default_value = 0.82
    return material


def main() -> None:
    opt = options()
    out_dir = ROOT / "output/sh2-hobilar/candidates"
    out_dir.mkdir(parents=True, exist_ok=True)
    beauty = out_dir / f"{opt.name}-{opt.team}.png"
    mask = out_dir / f"{opt.name}-{opt.team}_m.png"
    report = out_dir / f"{opt.name}-{opt.team}.json"
    for target in (beauty, mask, report):
        if target.exists():
            raise FileExistsError(target)
    for source in (opt.texture, opt.uv_mask):
        if not source.is_file():
            raise FileNotFoundError(source)
    if str(preview.ADDON_ROOT) not in sys.path:
        sys.path.insert(0, str(preview.ADDON_ROOT))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    sh2 = preview.SH2_ROOT / "meshes/units"
    models, animals = sh2 / "models", sh2 / "animals"
    rider = preview.import_gr2(models / "light_cavalry.high.GR2", sh2 / "animations/soldier/lc_idle_1.GR2")
    horse = preview.import_gr2(animals / "horse_light_cavalry.GR2", animals / "horse_ha_idle_look.GR2")
    lance = preview.import_gr2(models / "light_cavalry_lance.GR2")
    flag = preview.import_gr2(models / "lc_idle_1_flag.GR2")
    scene = bpy.context.scene
    scene.frame_set(opt.frame)
    preview.override_rider_texture(rider, opt.texture.resolve(), opt.uv_mask.resolve(), opt.team, front_team_only=True)
    preview.assign_basic_texture(horse, animals / "horse_light_cavalry.dds", "HobilarHorseNativeTexture")
    preview.assign_basic_texture(lance, models / "light_cavalry.dds", "HobilarLanceNativeTexture")
    for obj in flag:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(cloth_material(opt.team))
    rider_rig = next(o for o in rider if o.type == "ARMATURE")
    mount_info = mount_lance_forward(rider_rig, lance)
    registration = FlagRegistration(flag, lance)
    flag_info = registration.align_current_frame(rotate_trailing=False)
    if flag_info["rootError"] > 0.05:
        raise RuntimeError(f"Pennant attachment failed: {flag_info}")

    turntable = bpy.data.objects.new("HobilarTeamProofTurntable", None)
    bpy.context.collection.objects.link(turntable)
    for group in (rider, horse, lance, flag):
        for obj in group:
            if obj.parent is None:
                obj.parent = turntable
    turntable.rotation_euler.z = math.radians(opt.rotation)
    bpy.context.view_layer.update()
    meshes = [obj for group in (rider, horse, lance, flag) for obj in group if obj.type == "MESH"]
    bottom, top = preview.local_bounds(meshes)
    center, span = (bottom + top) / 2, top - bottom

    world = bpy.data.worlds.new("HobilarTeamProofWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.3, 0.3, 0.3, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
    scene.world = world
    for name, location, energy, size in (
        ("Key", (-195, -280, 615), 3_250_000, 160),
        ("Fill", (260, -80, 300), 700_000, 400),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        data.energy, data.size = energy, size
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        light.location = center + Vector(location) * max(span.z / 350.0, 0.001)
        preview.point(light, center)
    camera_data = bpy.data.cameras.new("HobilarOrtho30")
    camera = bpy.data.objects.new("HobilarOrtho30", camera_data)
    bpy.context.collection.objects.link(camera)
    distance = max(span.length * 2.5, 1)
    camera.location = center + Vector((0, -distance, distance * math.tan(math.radians(opt.angle))))
    preview.point(camera, center)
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
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.filter_size = 0.75
    scene.render.dither_intensity = 0
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.render.filepath = str(beauty)
    bpy.ops.render.render(write_still=True)

    preview.assign_team_mask_materials(rider, horse + lance, opt.uv_mask.resolve())
    selected = preview.emission_mask_material("HobilarMaskPennant", None)
    selected.node_tree.nodes.get("Emission").inputs["Color"].default_value = (1, 0, 0, 1)
    for obj in flag:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(selected)
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.render.filepath = str(mask)
    bpy.ops.render.render(write_still=True)
    report.write_text(json.dumps({
        "status": "static art/team-mask proof; not an atlas or installed unit",
        "beauty": str(beauty), "mask": str(mask), "team": opt.team,
        "cameraElevationDegrees": opt.angle, "rigTurntableDegrees": opt.rotation,
        "poseFrame": opt.frame, "lance": mount_info, "flag": flag_info,
        "teamSelected": "front torso cross plus all 18 pennant triangles",
        "notSelected": "back torso, horse, lance metal/shaft",
    }, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_TEAM_PROOF=" + report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
