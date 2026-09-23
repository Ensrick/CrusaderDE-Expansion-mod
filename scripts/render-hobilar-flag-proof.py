"""Quick headless Hobilar side proof with the SH2 cloth pennant on the lance.

The measured registration is provisional: inspect full motion before using it
in production sprite export. This script writes only an ignored PNG and JSON.
"""

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PREVIEW_PATH = ROOT / "scripts/preview-hobilar.py"
spec = importlib.util.spec_from_file_location("hobilar_preview_helpers", PREVIEW_PATH)
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
import hobilar_mount  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--original-direction", action="store_true", help="Reproduce first diagnostic with spearhead behind horse")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
OUT = ROOT / "output/sh2-hobilar/candidates" / (
    "hobilar-flag-side-proof-45-neutral.png" if args.original_direction
    else "hobilar-flag-side-proof-45-flipped-registered-neutral.png")
if OUT.exists():
    raise FileExistsError(OUT)
if str(preview.ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(preview.ADDON_ROOT))
import io_scene_gr2  # type: ignore  # noqa: E402

io_scene_gr2.register()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
sh2 = preview.SH2_ROOT / "meshes/units"
models = sh2 / "models"
animals = sh2 / "animals"
texture = ROOT / "output/sh2-hobilar/user-previews/gemini-x08t5n-20260922-020314-native.png"
if not texture.is_file():
    raise FileNotFoundError(texture)
rider = preview.import_gr2(models / "light_cavalry.high.GR2", sh2 / "animations/soldier/lc_idle_1.GR2")
horse = preview.import_gr2(animals / "horse_light_cavalry.GR2", animals / "horse_ha_idle_look.GR2")
lance = preview.import_gr2(models / "light_cavalry_lance.GR2")
flag = preview.import_gr2(models / "lc_idle_1_flag.GR2")
rider_rig = next(o for o in rider if o.type == "ARMATURE")
flag_rig = next(o for o in flag if o.type == "ARMATURE")
scene = bpy.context.scene
scene.frame_set(12)
preview.override_rider_texture(rider, texture, texture, "neutral", back_crossless=True)
preview.assign_basic_texture(horse, animals / "horse_light_cavalry.dds", "HobilarHorseNativeTexture")
preview.assign_basic_texture(lance, models / "light_cavalry.dds", "HobilarLanceNativeTexture")
if args.original_direction:
    hobilar_mount.mount(rider_rig, lance, "Bip01 Prop1", "Z", log=lambda s: print("HOBILAR_MOUNT=" + s))
else:
    # The mounted donor faces -Y. The lance's +Z end has the spearhead, so
    # point that end opposite the Prop1 bone's +Y direction, toward the horse.
    bone = rider_rig.pose.bones["Bip01 Prop1"]
    head = rider_rig.matrix_world @ bone.head
    direction = (rider_rig.matrix_world @ bone.tail - head).normalized()
    rotation = Vector((0, 0, 1)).rotation_difference(-direction).to_matrix().to_4x4()
    placement = Matrix.Translation(head) @ rotation
    for obj in lance:
        if obj.type == "MESH":
            obj.matrix_world = placement @ obj.matrix_world
            obj.parent = rider_rig
            obj.parent_type = "BONE"
            obj.parent_bone = "Bip01 Prop1"
            obj.matrix_parent_inverse = (rider_rig.matrix_world @ bone.matrix).inverted()
    print("HOBILAR_MOUNT=flipped lance +Z tip toward horse forward (-Prop1 direction)")

# All triangles in the imported flag mesh are the fabric material. The metal
# pole is a separate GR2, so only this material receives team selection later.
cloth = bpy.data.materials.new("NeutralPennantClothForTeamMask")
cloth.use_nodes = True
bsdf = cloth.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.86, 0.86, 0.83, 1)
bsdf.inputs["Roughness"].default_value = 0.82
for obj in flag:
    if obj.type == "MESH":
        for slot in range(len(obj.data.materials)):
            obj.data.materials[slot] = cloth

# The measured cloth root-edge midpoint is fixed through the idle animation.
# Put it on the mounted lance centerline at the same Y, retaining the donor's
# wind-driven deformation along the rest of the strip.
registration = Vector((-42.1627, 0.0, 35.9422))
# Imported mesh uses an Armature modifier but has no parent to the armature;
# the same world transform must be applied to BOTH objects.
for obj in flag:
    if obj.parent is None:
        obj.matrix_world = Matrix.Translation(registration) @ obj.matrix_world
bpy.context.view_layer.update()

turntable = bpy.data.objects.new("HobilarTurntable45", None)
bpy.context.collection.objects.link(turntable)
for group in (rider, horse, lance, flag):
    for obj in group:
        if obj.parent is None:
            obj.parent = turntable
turntable.rotation_euler.z = math.radians(45)
bpy.context.view_layer.update()
all_meshes = [obj for group in (rider, horse, lance, flag) for obj in group if obj.type == "MESH"]
bottom, top = preview.local_bounds(all_meshes)
center = (bottom + top) / 2
span = top - bottom

world = bpy.data.worlds.new("HobilarFlagProofWorld")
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
    data.energy = energy
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = center + Vector(location) * max(span.z / 350.0, 0.001)
    preview.point(obj, center)

camera_data = bpy.data.cameras.new("HobilarFlagProofCamera")
camera = bpy.data.objects.new("HobilarFlagProofCamera", camera_data)
bpy.context.collection.objects.link(camera)
angle = math.radians(30)
distance = max(span.length * 2.5, 1)
camera.location = center + Vector((0, -distance, distance * math.tan(angle)))
preview.point(camera, center)
camera_data.type = "ORTHO"
camera_data.ortho_scale = max(span.x, span.y * 0.9, span.z) * 1.32
camera_data.clip_end = distance * 10
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
scene.cycles.use_denoising = False
scene.render.resolution_x = 768
scene.render.resolution_y = 768
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.threads_mode = "FIXED"
scene.render.threads = 2
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium High Contrast"
scene.render.filepath = str(OUT)
scene.render.image_settings.compression = 15
print("HOBILAR_FLAG_PROOF=" + json.dumps({"out": str(OUT), "registration": list(registration),
                                         "camera_angle": 30, "turntable_rotation": 45,
                                         "lance_forward": not args.original_direction,
                                         "texture": str(texture)}))
bpy.ops.render.render(write_still=True)
