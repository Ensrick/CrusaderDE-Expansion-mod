"""Two-facing red/blue shield proof, independent of the production renderer."""

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def import_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


proof = import_script("hobilar_color_proof_helpers", ROOT / "scripts/render-hobilar-color-mask-proof.py")
sample, motion = proof.sample, proof.motion
preview, team_proof = proof.preview, proof.team_proof
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402

PLAN = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"
TEXTURE = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png"
UV_MASK = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--candidate", type=Path,
                    default=ROOT / "output/sh2-hobilar/shield-team-candidate-20260922")
parser.add_argument("--out", type=Path,
                    default=ROOT / "output/sh2-hobilar/shield-team-render-proof-20260922-v2")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = parser.parse_args(argv)
SHIELD = opt.candidate.resolve()
OUT = opt.out.resolve()
if OUT.exists():
    raise FileExistsError(OUT)
OUT.mkdir(parents=True)
candidate = json.loads((SHIELD / "manifest.json").read_text(encoding="utf8"))
plan = json.loads(PLAN.read_text(encoding="utf8"))
action = next(row for row in plan["actions"] if row["name"] == "lc_idle_1")
frames = [next(row for row in plan["frames"] if row["action"] == "lc_idle_1"
               and row["direction"] == d and row["sampleIndex"] == 10)
          for d in (0, 2)]
sys.path.insert(0, str(motion.ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402
io_scene_gr2.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
camera = sample.setup_camera(plan)
proof.configure_cycles(16)
proof.scene_lighting()
lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
bpy.context.view_layer.update()
base_orbit = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
rider = motion.import_gr2(motion.SH2 / "models/light_cavalry.high.GR2",
                          motion.SH2 / "animations/soldier/lc_idle_1.GR2")
horse = motion.import_gr2(motion.SH2 / "animals/horse_light_cavalry.GR2",
                          motion.SH2 / "animals" / f"{action['horseClip']}.GR2")
flag = motion.import_gr2(motion.SH2 / "models" / f"{action['flagClip']}.GR2")
lance = motion.import_gr2(motion.SH2 / "models/light_cavalry_lance.GR2")
shield = motion.import_gr2(motion.SH2 / "models/light_cavalry_shield.GR2")
groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
rig = motion.rig_of(rider, "rider")
sample.assign_action(rig, repeats=2)
sample.assign_action(motion.rig_of(horse, "horse"))
sample.assign_action(motion.rig_of(flag, "flag"))
bpy.context.scene.frame_set(1)
hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
mount_lance_forward(rig, lance)
registration = FlagRegistration(flag, lance)
proof.set_neutral_materials(groups, TEXTURE, UV_MASK)


def snapshot():
    return {obj.name: ([mat for mat in obj.data.materials],
                       [face.material_index for face in obj.data.polygons])
            for objects in groups.values() for obj in objects if obj.type == "MESH"}


def restore(state):
    for objects in groups.values():
        for obj in objects:
            if obj.type != "MESH":
                continue
            materials, indices = state[obj.name]
            obj.data.materials.clear()
            for material in materials:
                obj.data.materials.append(material)
            for polygon, index in zip(obj.data.polygons, indices):
                polygon.material_index = index


neutral_state = snapshot()
scene = bpy.context.scene
scene.render.resolution_x = plan["settings"]["canvasPixels"]
scene.render.resolution_y = plan["settings"]["canvasPixels"]
scene.render.resolution_percentage = 100
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
report = {"schema": "hobilar-shield-team-render-proof-v1",
          "status": "offline 16-sample color/mask art proof; no atlas/install",
          "sourceCandidate": str(SHIELD / "manifest.json"),
          "sourceCandidateHashes": candidate["files"],
          "sourceBatchPlan": str(PLAN), "facings": [0, 2], "rows": []}
for frame in frames:
    direction = frame["direction"]
    orbit = Matrix.Rotation(math.radians(direction * 45), 4, "Z")
    for obj in [camera] + lights:
        obj.matrix_world = orbit @ base_orbit[obj.name]
    phase = frame["timeSeconds"] / action["durationSeconds"]
    timeline = 1 + min(1, phase) * 100
    scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
    placement = registration.align_current_frame()
    if placement["rootError"] > 0.05:
        raise ValueError(placement)
    pivot = world_to_camera_view(scene, camera, Vector(frame["groundAnchorWorld"]))
    if abs(pivot.x - frame["groundPivotBottomOriginNormalized"][0]) > 1e-5 or \
       abs(pivot.y - frame["groundPivotBottomOriginNormalized"][1]) > 1e-5:
        raise RuntimeError(f"Camera ground pivot changed: {frame['key']}: {pivot.x}, {pivot.y}")
    row = {"frame": frame["key"], "direction": direction,
           "sourceFrames": frame["sourceFrames"], "pennant": placement,
           "beauty": {}, "masks": {}}
    for team in ("red", "blue"):
        for variant in ("native", "candidate"):
            restore(neutral_state)
            preview.override_rider_texture(rider, TEXTURE, UV_MASK, team,
                                           front_team_only=True)
            cloth = team_proof.cloth_material(team)
            for obj in flag:
                if obj.type == "MESH":
                    obj.data.materials.clear()
                    obj.data.materials.append(cloth)
            shield_texture = (motion.SH2 / "models/light_cavalry.dds" if variant == "native"
                              else SHIELD / f"shield-{team}-preview-diffuse.png")
            preview.assign_basic_texture(shield, shield_texture,
                                         f"HobilarShield{variant.title()}{team.title()}")
            scene.view_settings.view_transform = "Standard"
            scene.view_settings.look = "Medium High Contrast"
            out = OUT / f"{frame['key']}-{team}-{variant}.png"
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)
            row["beauty"][f"{team}-{variant}"] = out.name
    for variant in ("native", "candidate"):
        restore(neutral_state)
        proof.set_mask_materials(groups, UV_MASK)
        if variant == "candidate":
            mask_image = bpy.data.images.load(str(SHIELD / "shield-face-uvmask.png"),
                                              check_existing=True)
            mask_image.alpha_mode = "CHANNEL_PACKED"
            mask_image.colorspace_settings.name = "Non-Color"
            shield_mask = preview.emission_mask_material("HobilarShieldFaceTeamMask",
                                                         mask_image)
            for obj in shield:
                if obj.type == "MESH":
                    obj.data.materials.clear()
                    obj.data.materials.append(shield_mask)
                    for polygon in obj.data.polygons:
                        polygon.material_index = 0
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        out = OUT / f"{frame['key']}-{variant}_m.png"
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        row["masks"][variant] = out.name
    report["rows"].append(row)
(OUT / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
print("HOBILAR_SHIELD_TEAM_PROOF=" + str(OUT / "manifest.json"))
