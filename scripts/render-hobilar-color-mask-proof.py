"""Render three bounded Hobilar motion frames as neutral beauty + raw team mask.

Uses the same donor timing and 30-degree fixed-pivot camera as the batch plan.
This is an offline art gate, not shadow compositing, atlas packing, or install.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def import_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sample = import_script("hobilar_batch_sample_helpers", ROOT / "scripts/render-hobilar-batch-sample.py")
preview = import_script("hobilar_preview_helpers", ROOT / "scripts/preview-hobilar.py")
team_proof = import_script("hobilar_team_proof_helpers", ROOT / "scripts/render-hobilar-team-proof.py")
motion = sample.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--texture", type=Path, default=ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png")
    p.add_argument("--uv-mask", type=Path, default=ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--direction", type=int, default=2, help="Eight-way facing index 0..7")
    return p.parse_args(argv)


def selected_frames(plan: dict, direction: int) -> list[dict]:
    actions = {a["name"]: a for a in plan["actions"]}
    wanted = {}
    for name in ("lc_canter_attack", "lc_stationary_attack"):
        wanted[name] = actions[name]["samplesPerFacing"] // 2
    wanted["lc_death"] = actions["lc_death"]["samplesPerFacing"] - 1
    frames = [frame for frame in plan["frames"] if frame["direction"] == direction and
              frame["action"] in wanted and frame["sampleIndex"] == wanted[frame["action"]]]
    if len(frames) != 3:
        raise AssertionError(f"Expected 3 selected color/mask frames, found {len(frames)}")
    return frames


def scene_lighting() -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("HobilarCandidateWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.3, 0.3, 0.3, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
    scene.world = world
    target = Vector((0, 0, 180))
    for name, location, energy, size in (
        ("HobilarKey", (-195, -280, 615), 3_250_000, 160),
        ("HobilarFill", (260, -80, 300), 700_000, 400),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        data.energy, data.size = energy, size
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        light.location = Vector(location)
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()


def configure_cycles(samples: int) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.filter_size = 0.75
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.dither_intensity = 0.0
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"


def set_neutral_materials(groups: dict, texture: Path, uv_mask: Path) -> int:
    # The red cross in the artist image has been converted to neutral shaded
    # RGB. Team selection is solely in the separate mask pass below.
    preview.override_rider_texture(groups["rider"], texture, uv_mask, "neutral")
    preview.assign_basic_texture(groups["horse"], motion.SH2 / "animals/horse_light_cavalry.dds", "HobilarHorseNative")
    preview.assign_basic_texture(groups["lance"] + groups["shield"], motion.SH2 / "models/light_cavalry.dds", "HobilarEquipmentNative")
    cloth = team_proof.cloth_material("neutral")
    faces = 0
    for obj in groups["flag"]:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(cloth)
            faces += len(obj.data.polygons)
    if faces != 18:
        raise RuntimeError(f"Expected 18 pennant fabric triangles, got {faces}")
    return faces


def set_mask_materials(groups: dict, uv_mask: Path) -> int:
    preview.assign_team_mask_materials(groups["rider"],
                                       groups["horse"] + groups["lance"] + groups["shield"],
                                       uv_mask)
    selected = preview.emission_mask_material("HobilarMaskPennant", None)
    selected.node_tree.nodes.get("Emission").inputs["Color"].default_value = (1, 0, 0, 1)
    faces = 0
    for obj in groups["flag"]:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(selected)
            faces += len(obj.data.polygons)
    return faces


def projected_shadow_triangles(groups: dict, camera: bpy.types.Object, size: int) -> list:
    """Project the compact mounted-unit shadow seen in native DE cavalry.

    The native Knight shadow stays under the horse. Its long held weapon does
    not cast a full silhouette, so the Hobilar lance and cloth pennant are
    intentionally excluded; shield remains because it stays by the rider.
    """
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    projected = []
    for kind in ("rider", "horse", "shield"):
        objects = groups[kind]
        for original in objects:
            if original.type != "MESH" or original.hide_render:
                continue
            evaluated = original.evaluated_get(deps)
            mesh = evaluated.to_mesh()
            try:
                mesh.calc_loop_triangles()
                points = []
                for vertex in mesh.vertices:
                    world = evaluated.matrix_world @ vertex.co
                    height = max(0.0, world.z)
                    ground = Vector((world.x + 0.035 * height,
                                     world.y - 0.09 * height, 0.0))
                    point = world_to_camera_view(scene, camera, ground)
                    points.append([round(point.x * size, 4),
                                   round((1 - point.y) * size, 4)])
                projected.extend([[points[index] for index in triangle.vertices]
                                  for triangle in mesh.loop_triangles])
            finally:
                evaluated.to_mesh_clear()
    return projected


def main() -> None:
    opt = args()
    if not 8 <= opt.samples <= 128:
        raise ValueError("--samples must be 8..128")
    if not 0 <= opt.direction < 8:
        raise ValueError("--direction must be 0..7")
    plan = json.loads(opt.plan.resolve().read_text(encoding="utf-8"))
    if plan["schema"] != "hobilar-batch-plan-v1":
        raise ValueError("Unknown batch plan schema")
    out = opt.out.resolve()
    if out.exists() and ((out / "proof-manifest.json").exists() or list(out.glob("*.png"))):
        raise FileExistsError(out)
    for path in (opt.texture, opt.uv_mask):
        if not path.is_file():
            raise FileNotFoundError(path)
    out.mkdir(parents=True, exist_ok=True)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(plan)
    sample.orbit_camera(camera, plan, opt.direction * 45)
    configure_cycles(opt.samples)
    scene_lighting()
    actions = {a["name"]: a for a in plan["actions"]}
    report = {"schema": "hobilar-color-mask-motion-proof-v1",
              "status": "three-frame neutral beauty and raw team-mask proof; no shadow or atlas",
              "plan": str(opt.plan.resolve()), "cameraFacing": opt.direction,
              "texture": str(opt.texture.resolve()), "uvMask": str(opt.uv_mask.resolve()),
              "cyclesSamples": opt.samples, "frames": []}
    for frame in selected_frames(plan, opt.direction):
        name = frame["action"]
        action = actions[name]
        rider = motion.import_gr2(motion.SH2 / "models/light_cavalry.high.GR2",
                                  motion.SH2 / "animations/soldier" / f"{name}.GR2")
        horse = motion.import_gr2(motion.SH2 / "animals/horse_light_cavalry.GR2",
                                  motion.SH2 / "animals" / f"{action['horseClip']}.GR2")
        flag = motion.import_gr2(motion.SH2 / "models" / f"{action['flagClip']}.GR2")
        lance = motion.import_gr2(motion.SH2 / "models/light_cavalry_lance.GR2")
        shield = motion.import_gr2(motion.SH2 / "models/light_cavalry_shield.GR2")
        groups = {"rider": rider, "horse": horse, "flag": flag,
                  "lance": lance, "shield": shield}
        rig = motion.rig_of(rider, "rider")
        sample.assign_action(rig)
        sample.assign_action(motion.rig_of(horse, "horse"),
                             freeze="freeze" in action["horseTiming"])
        sample.assign_action(motion.rig_of(flag, "flag"))
        phase = frame["timeSeconds"] / action["durationSeconds"]
        timeline = 1 + min(1, phase) * 100
        bpy.context.scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
        hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount = mount_lance_forward(rig, lance)
        registration = FlagRegistration(flag, lance)
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > 0.05:
            raise RuntimeError(f"Pennant root detaches: {frame['key']}: {pennant}")
        faces = set_neutral_materials(groups, opt.texture.resolve(), opt.uv_mask.resolve())
        pivot = world_to_camera_view(bpy.context.scene, camera,
                                     Vector(plan["settings"]["groundAnchorWorld"]))
        if abs(pivot.x - frame["groundPivotBottomOriginNormalized"][0]) > 1e-5 or \
           abs(pivot.y - frame["groundPivotBottomOriginNormalized"][1]) > 1e-5:
            raise RuntimeError(f"Pivot mismatch for {frame['key']}")
        color = out / frame["candidateColorFile"]
        mask = out / frame["candidateMaskFile"]
        shadow_geometry = out / f"{frame['key']}.shadow.json"
        triangles = projected_shadow_triangles(groups, camera, plan["settings"]["canvasPixels"])
        shadow_geometry.write_text(json.dumps(triangles, separators=(",", ":")), encoding="utf-8")
        scene = bpy.context.scene
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "Medium High Contrast"
        scene.render.filepath = str(color)
        bpy.ops.render.render(write_still=True)
        selected_faces = set_mask_materials(groups, opt.uv_mask.resolve())
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        scene.render.filepath = str(mask)
        bpy.ops.render.render(write_still=True)
        report["frames"].append({"key": frame["key"], "color": color.name,
                                 "mask": mask.name, "sourceFrames": frame["sourceFrames"],
                                 "shadowGeometry": shadow_geometry.name,
                                 "shadowTriangleCount": len(triangles),
                                 "shadowGroups": ["rider", "horse", "shield"],
                                 "pivotBottomOrigin": [pivot.x, pivot.y],
                                 "lanceMount": mount, "pennant": pennant,
                                 "teamSelectedPennantTriangles": selected_faces,
                                 "neutralBeautyPennantTriangles": faces})
        sample.remove_group(rider + horse + flag + lance + shield)
        print("HOBILAR_COLOR_MASK_FRAME=" + frame["key"], flush=True)
    (out / "proof-manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_COLOR_MASK_MANIFEST=" + str(out / "proof-manifest.json"))


if __name__ == "__main__":
    main()
