"""Low-sample SC2 Templar / SH3 Champion foot+mounted pose proof.

Run only via run-knight-donor-static.ps1. Uses staged originals from the two
installed games and writes ignored preview PNGs; no game/mod file is modified.
This is a bind/pose/material fit diagnostic, not a production sprite bake.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy  # type: ignore
from mathutils import Matrix, Quaternion, Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from read_ranger_animations import read_animation

AUDIT = ROOT / "output/knight-donor-audit"
SOURCES = AUDIT / "local-source"
PROOFS = {
    "SHC2": {
        "body": "sc2-rider-model.json", "horse": "sc2-horse-model.json",
        "weapon": "sc2-mace-model.json", "shield": None,
        "bodyTexture": "textures/characters/knight_templar/knight_templar.colour.dds",
        "horseTexture": "textures/characters/knight_horse/knight_templar_horse.colour.dds",
        "weaponTexture": "textures/characters/knight_templar/knight_templar.colour.dds",
        "footClip": "hero.knight.idle_01",
        "mountedClip": "hero.knight.horseback_idle_01",
    },
    "SH3": {
        "body": "sh3-rider-model.json", "horse": "sh3-horse-model.json",
        "weapon": "sh3-sword-model.json", "shield": "sh3-shield-model.json",
        "bodyTexture": "textures/characters/knight/knight.colour.dds",
        "horseTexture": "textures/characters/knight_horse/knight_horse.colour.dds",
        "bodyReflection": "textures/characters/knight/knight.reflection.dds",
        "horseReflection": "textures/characters/knight_horse/knight_horse.reflection.dds",
        "weaponTexture": "textures/props/weapons.colour.dds",
        "weaponReflection": "textures/props/weapons.specular.dds",
        "shieldTexture": "textures/props/weapon_shield.colour.dds",
        "shieldReflection": "textures/props/weapon_shield.reflection.dds",
        "footClip": "hero.knight.idle",
        "mountedClip": "hero.knight.horseback_idle",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def matrix(t, q):
    return (Matrix.Translation(Vector(t)) @
            Quaternion((q[3], q[0], q[1], q[2])).conjugated().to_matrix().to_4x4())


def material(name: str, path: Path, metallic: float, roughness: float,
             reflection: Path | None = None):
    image = bpy.data.images.load(str(path), check_existing=True)
    image.alpha_mode = "CHANNEL_PACKED"
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    nodes = result.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    shader = nodes["Principled BSDF"]
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    result.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    if reflection is not None:
        shine_image = bpy.data.images.load(str(reflection), check_existing=True)
        shine_image.colorspace_settings.name = "Non-Color"
        shine = nodes.new("ShaderNodeTexImage")
        shine.image = shine_image
        grey = nodes.new("ShaderNodeRGBToBW")
        result.node_tree.links.new(shine.outputs["Color"], grey.inputs["Color"])
        metal_map = nodes.new("ShaderNodeMapRange")
        metal_map.inputs["From Min"].default_value = 0.0
        metal_map.inputs["From Max"].default_value = 1.0
        metal_map.inputs["To Min"].default_value = metallic * 0.65
        metal_map.inputs["To Max"].default_value = min(metallic * 1.30, 1.0)
        result.node_tree.links.new(grey.outputs["Val"], metal_map.inputs["Value"])
        result.node_tree.links.new(metal_map.outputs["Result"], shader.inputs["Metallic"])
        rough_map = nodes.new("ShaderNodeMapRange")
        rough_map.inputs["From Min"].default_value = 0.0
        rough_map.inputs["From Max"].default_value = 1.0
        rough_map.inputs["To Min"].default_value = roughness * 1.15
        rough_map.inputs["To Max"].default_value = roughness * 0.65
        result.node_tree.links.new(grey.outputs["Val"], rough_map.inputs["Value"])
        result.node_tree.links.new(rough_map.outputs["Result"], shader.inputs["Roughness"])
    return result


def mesh_object(name: str, source: dict, materials: list, segments: list[dict]):
    mesh = bpy.data.meshes.new(name + "Mesh")
    ids = source["indices"]
    mesh.from_pydata(source["positions"], [],
                     [ids[i:i + 3] for i in range(0, len(ids), 3)])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        u, v = source["uv"][loop.vertex_index]
        uv.data[loop.index].uv = (u, 1 - v)
    for face in mesh.polygons:
        face.use_smooth = True
    for mat in materials:
        mesh.materials.append(mat)
    for segment in segments:
        index = segment["materialIndex"]
        if index >= len(materials):
            raise ValueError(f"{name}: material index {index} has no material")
        first = segment["firstFace"]
        for face in mesh.polygons[first:first + segment["faceCount"]]:
            face.material_index = index
    return obj


def skinned(name: str, source: dict, materials: list, segments: list[dict]):
    obj = mesh_object(name, source, materials, segments)
    armature = bpy.data.armatures.new(name + "Skeleton")
    rig = bpy.data.objects.new(name + "Rig", armature)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    world = []
    for bone_name, parent, _inv_t, _inv_q, t, q in source["bones"]:
        local = matrix(t, q)
        pose = local if parent < 0 else world[parent] @ local
        world.append(pose)
        bone = armature.edit_bones.new(bone_name)
        bone.head = pose.translation
        bone.tail = bone.head + pose.to_3x3() @ Vector((0, 8, 0))
        bone.matrix = pose
        if parent >= 0:
            bone.parent = armature.edit_bones[source["bones"][parent][0]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone_name, *_ in source["bones"]:
        obj.vertex_groups.new(name=bone_name)
    for vertex, weights in enumerate(source["weights"]):
        for bone, weight in weights:
            obj.vertex_groups[bone].add([vertex], weight, "REPLACE")
    modifier = obj.modifiers.new(name + "Skin", "ARMATURE")
    modifier.object = rig
    obj.parent = rig
    return obj, rig


def sample_track(track: list[dict], seconds: float):
    times = [key["time"] for key in track]
    i = bisect.bisect_right(times, seconds)
    if i <= 0:
        return track[0]["values"], track[0]["values"], 0.0
    if i >= len(track):
        return track[-1]["values"], track[-1]["values"], 0.0
    left, right = track[i - 1], track[i]
    f = (seconds - left["time"]) / (right["time"] - left["time"])
    return left["values"], right["values"], f


def apply_pose(rig, model: dict, bank: dict, clip_name: str, seconds: float):
    clip = bank["clips"][clip_name]
    p0, p1, fp = sample_track(clip["positions"], seconds)
    q0, q1, fq = sample_track(clip["rotations"], seconds)
    if abs(fp - fq) > 1e-4:
        raise ValueError("Translation/rotation sample times differ")
    indices = {bone[0]: i for i, bone in enumerate(bank["bones"])}
    missing = []
    for bone_name, _parent, _it, _iq, bind_t, bind_q in model["bones"]:
        pose_bone = rig.pose.bones[bone_name]
        if bone_name not in indices:
            pose_bone.matrix_basis = Matrix.Identity(4)
            missing.append(bone_name)
            continue
        i = indices[bone_name]
        translation = Vector(p0[i]).lerp(Vector(p1[i]), fp)
        left = Quaternion((q0[i][3], q0[i][0], q0[i][1], q0[i][2])).conjugated()
        right = Quaternion((q1[i][3], q1[i][0], q1[i][1], q1[i][2])).conjugated()
        transform = Matrix.Translation(translation) @ left.slerp(right, fq).to_matrix().to_4x4()
        if _parent < 0:
            # SC2's horse animation bank has a root rest origin, whereas the
            # otherwise matching horse model root rests at (0, 160, 177).
            # Keep the clip's native relative motion, aligned to the model's
            # actual rest frame. SH3's root correction is effectively identity.
            bank_root = bank["bones"][i]
            transform = (matrix(bind_t, bind_q) @
                         matrix(bank_root[4], bank_root[5]).inverted() @ transform)
        pose_bone.matrix_basis = matrix(bind_t, bind_q).inverted() @ transform
    bpy.context.view_layer.update()
    return {"name": clip_name, "seconds": seconds,
            "durationSeconds": clip["duration"], "missingModelBoneTracks": missing}


def attach_prop(obj, rig, bone_name: str):
    obj.matrix_world = rig.matrix_world @ rig.pose.bones[bone_name].matrix
    bpy.context.view_layer.update()


def bounds(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        vertices = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
        return {"min": [round(min(v[i] for v in vertices), 4) for i in range(3)],
                "max": [round(max(v[i] for v in vertices), 4) for i in range(3)]}
    finally:
        evaluated.to_mesh_clear()


def point(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_scene(samples: int, size: int, turn: float):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("KnightPreviewWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.3, 0.3, 0.3, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
    scene.world = world
    root = bpy.data.objects.new("KnightTurntable", None)
    bpy.context.collection.objects.link(root)
    root.rotation_euler.z = math.radians(turn)
    target = Vector((0, -15, 175))
    camera_data = bpy.data.cameras.new("PreviewOrtho30")
    camera = bpy.data.objects.new("PreviewOrtho30", camera_data)
    bpy.context.collection.objects.link(camera)
    distance = 900.0
    camera.location = target + Vector((0, -distance, distance * math.tan(math.radians(30))))
    point(camera, target)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 520.0
    camera_data.clip_end = 4000
    scene.camera = camera
    for name, location, energy, radius in (
        ("PreviewKey", (-195, -280, 615), 3_250_000, 160),
        ("PreviewFill", (260, -80, 300), 700_000, 400),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        data.energy = energy
        data.size = radius
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        light.location = Vector(location)
        point(light, Vector((0, 0, 120)))
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filter_size = 0.75
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    return scene, root


def render_one(game: str, mode: str, out: Path, samples: int, size: int,
               turn: float, segments: dict, clip_override: str | None = None,
               pose_seconds: float = 0.15, hero_prefix: str = "hero.knight"):
    config = PROOFS[game]
    scene, root = setup_scene(samples, size, turn)
    source = SOURCES / game
    body_model = json.loads((AUDIT / config["body"]).read_text(encoding="utf-8"))
    horse_model = json.loads((AUDIT / config["horse"]).read_text(encoding="utf-8"))
    weapon_model = json.loads((AUDIT / config["weapon"]).read_text(encoding="utf-8"))
    if game == "SH3":
        # Material index order comes from the model's MBUS segments and the
        # donor materials.xml: body = reflection,texture; horse = texture,reflection.
        body_mats = [
            material("SH3 Body Reflective", source / config["bodyTexture"],
                     0.72, 0.25, source / config["bodyReflection"]),
            material("SH3 Body Fabric", source / config["bodyTexture"], 0.06, 0.68),
        ]
        horse_mats = [
            material("SH3 Horse Fabric", source / config["horseTexture"], 0.06, 0.70),
            material("SH3 Horse Reflective", source / config["horseTexture"],
                     0.58, 0.30, source / config["horseReflection"]),
        ]
    else:
        body_mats = [material("SC2 Templar Body", source / config["bodyTexture"],
                              0.18, 0.62)]
        horse_mats = [material("SC2 Barded Horse", source / config["horseTexture"],
                               0.06, 0.72)]
    weapon_mat = material(game + "Weapon", source / config["weaponTexture"],
                          0.65, 0.30,
                          source / config["weaponReflection"]
                          if config.get("weaponReflection") else None)
    body, rig = skinned(game + "Body", body_model, body_mats,
                        segments[(game, "rider")])
    horse, horse_rig = skinned(game + "Horse", horse_model, horse_mats,
                               segments[(game, "horse")])
    weapon = mesh_object(game + "Weapon", weapon_model, [weapon_mat],
                         segments[(game, "mace" if game == "SHC2" else "sword")])
    shield = None
    if config["shield"]:
        shield_model = json.loads((AUDIT / config["shield"]).read_text(encoding="utf-8"))
        shield_mat = material(game + "Shield", source / config["shieldTexture"],
                              0.55, 0.33, source / config["shieldReflection"])
        shield = mesh_object(game + "Shield", shield_model, [shield_mat],
                             segments[(game, "shield")])
    hero_bank = read_animation(source / "animations/characters/hero_master.anim",
                               prefix=hero_prefix)
    horse_bank = read_animation(source / "animations/characters/animal.horse_master.anim",
                                prefix="animal.horse")
    is_foot = mode.startswith("foot")
    clip = clip_override or (config["footClip"] if is_foot else config["mountedClip"])
    rider_pose = apply_pose(rig, body_model, hero_bank, clip, pose_seconds)
    horse_pose = apply_pose(horse_rig, horse_model, horse_bank,
                            "animal.horse.idle_01", 0.15)
    attach_prop(weapon, rig, "Bip01 Prop1")
    if shield is not None:
        attach_prop(shield, rig, "Bip01 Prop2")
    for obj in (rig, horse_rig, weapon) + ((shield,) if shield else ()):
        obj.parent = root
    root.rotation_euler.z = math.radians(turn)
    horse.hide_render = is_foot
    if shield is not None:
        shield.hide_render = is_foot  # SH3 knight.lua mounts shield only on horseback.
    bpy.context.view_layer.update()
    geometry_bounds = {"rider": bounds(body), "horse": bounds(horse),
                       "weapon": bounds(weapon)}
    if shield is not None:
        geometry_bounds["shield"] = bounds(shield)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    return {"game": game, "mode": mode, "output": str(out),
            "pose": rider_pose, "horsePose": horse_pose,
            "meshSourceSha256": {k: sha256(AUDIT / config[k])
                                 for k in ("body", "horse", "weapon", "shield")
                                 if config.get(k)},
            "donorTextureSha256": {k: sha256(source / config[k])
                                   for k in ("bodyTexture", "horseTexture", "weaponTexture", "shieldTexture",
                                             "bodyReflection", "horseReflection", "weaponReflection", "shieldReflection")
                                   if config.get(k)},
            "evaluatedBounds": geometry_bounds,
            "materialMode": "SH3 MBUS reflection/texture split with approximate Blender metallic/roughness from reflection map"
                            if game == "SH3" else "single SC2 source material, approximate Blender PBR",
            "nativeShieldOnlyMounted": game == "SH3",
            "turnDegrees": turn, "cameraElevationDegrees": 30,
            "cameraOrthographicScale": 520, "samples": samples, "imageSize": size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--size", type=int, default=448)
    parser.add_argument("--turn", type=float, default=35.0)
    parser.add_argument("--attack-check", action="store_true",
                        help="Also render three SH3 foot hack poses to inspect grip")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if args.samples < 2 or args.samples > 24 or args.size < 256 or args.size > 768:
        parser.error("Bounded preview only: 2..24 samples and 256..768 pixels")
    if args.out.exists():
        parser.error(f"Refusing to overwrite existing preview: {args.out}")
    args.out.mkdir(parents=True)
    manifest = AUDIT / "manifest.json"
    if not manifest.is_file():
        parser.error(f"Run inventory-knight-donors.py first: {manifest}")
    geometry = AUDIT / "geometry-smoke.json"
    if not geometry.is_file():
        parser.error(f"Run probe-knight-models.py first: {geometry}")
    geometry_report = json.loads(geometry.read_text(encoding="utf-8"))
    segments = {(row["game"], row["label"]): row["materialSegments"]
                for row in geometry_report["models"]}
    results = []
    for game in ("SHC2", "SH3"):
        for mode in ("foot", "mounted"):
            output = args.out / f"{game.lower()}-{mode}.png"
            results.append(render_one(game, mode, output, args.samples, args.size,
                                      args.turn, segments))
            print("KNIGHT_PREVIEW", game, mode, output, flush=True)
    if args.attack_check:
        for seconds in (0.4, 0.8, 1.2):
            mode = f"foot-attack-hack-{int(seconds * 10):02d}"
            output = args.out / f"sh3-{mode}.png"
            results.append(render_one("SH3", mode, output, args.samples,
                                      args.size, args.turn, segments,
                                      clip_override="hero.knight.attack_hack",
                                      pose_seconds=seconds))
            print("KNIGHT_PREVIEW", "SH3", mode, output, flush=True)
    report = {"scope": "Static low-sample original-donor pose proof only; no atlas/runtime",
              "sourceManifestSha256": sha256(manifest),
              "limitations": [
                  "Donor diffuse and SH3 reflection masks are used with approximate Blender PBR; original Vision shaders/normals and final team-color masks are not recreated.",
                  "Rigid prop placement uses raw Prop1/Prop2 bone transforms and needs visual grip/orientation QA.",
                  "SH3 Spine1 is held in its model bind pose because the hero bank lacks that track.",
                  "Horse and rider native clips are sampled at the same time; synchronized full motion and mount transition are not proved.",
                  "Camera/light/shadow are first-pass proof values, not approved sprite settings.",
              ], "renders": results}
    (args.out / "manifest.json").write_text(json.dumps(report, indent=2),
                                             encoding="utf-8")
    print("KNIGHT_PREVIEW_MANIFEST", args.out / "manifest.json", flush=True)


if __name__ == "__main__":
    main()
