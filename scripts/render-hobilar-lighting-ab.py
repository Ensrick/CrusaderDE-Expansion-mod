"""Headless two-look Hobilar idle beauty comparison at the batch camera/scale.

Uses the same donor assembly, neutral texture, fixed pivot, camera, and lights
as the bounded color/mask proof. Only Blender's Standard Look changes.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def import_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


proof = import_script("hobilar_color_proof_helpers", ROOT / "scripts/render-hobilar-color-mask-proof.py")
sample = proof.sample
motion = proof.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402

PLAN = ROOT / "output/sh2-hobilar/batch-plan-20260922-v3.json"
TEXTURE = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png"
UV_MASK = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-front-cross-uvmask.png"
OUT = ROOT / "output/sh2-hobilar/lighting-ab-20260922"
if OUT.exists() and list(OUT.glob("*.png")):
    raise FileExistsError(OUT)
OUT.mkdir(parents=True, exist_ok=True)
plan = json.loads(PLAN.read_text(encoding="utf8"))
action = next(a for a in plan["actions"] if a["name"] == "lc_idle_1")
index = action["samplesPerFacing"] // 2
frame = next(f for f in plan["frames"] if f["action"] == "lc_idle_1" and
             f["direction"] == 1 and f["sampleIndex"] == index)
sys.path.insert(0, str(motion.ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402
io_scene_gr2.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
camera = sample.setup_camera(plan)
sample.orbit_camera(camera, plan, 45)
proof.configure_cycles(16)
proof.scene_lighting()
rider = motion.import_gr2(motion.SH2 / "models/light_cavalry.high.GR2",
                          motion.SH2 / "animations/soldier/lc_idle_1.GR2")
horse = motion.import_gr2(motion.SH2 / "animals/horse_light_cavalry.GR2",
                          motion.SH2 / "animals" / f"{action['horseClip']}.GR2")
flag = motion.import_gr2(motion.SH2 / "models" / f"{action['flagClip']}.GR2")
lance = motion.import_gr2(motion.SH2 / "models/light_cavalry_lance.GR2")
shield = motion.import_gr2(motion.SH2 / "models/light_cavalry_shield.GR2")
groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
rig = motion.rig_of(rider, "rider")
sample.assign_action(rig)
sample.assign_action(motion.rig_of(horse, "horse"), freeze="freeze" in action["horseTiming"])
sample.assign_action(motion.rig_of(flag, "flag"))
phase = frame["timeSeconds"] / action["durationSeconds"]
timeline = 1 + min(1, phase) * 100
bpy.context.scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
mount_lance_forward(rig, lance)
registration = FlagRegistration(flag, lance)
placement = registration.align_current_frame()
proof.set_neutral_materials(groups, TEXTURE, UV_MASK)
scene = bpy.context.scene
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.render.resolution_x = plan["settings"]["canvasPixels"]
scene.render.resolution_y = plan["settings"]["canvasPixels"]
scene.render.resolution_percentage = 100
settings = {"frame": frame["key"], "direction": 1, "cameraElevationDegrees": 30,
            "candidatePPU": 82, "cyclesSamples": 16, "neutralTexture": str(TEXTURE),
            "flagPlacement": placement, "looks": []}
for look, slug in (("Medium High Contrast", "medium-high-contrast"), ("None", "none")):
    scene.view_settings.look = look
    out = OUT / f"hobilar-idle-d01-{slug}.png"
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    settings["looks"].append({"look": look, "file": out.name})
(OUT / "render-settings.json").write_text(json.dumps(settings, indent=2), encoding="utf8")
print("HOBILAR_LIGHTING_AB=" + str(OUT / "render-settings.json"))
