"""Bounded headless donor-pennant size proof (idle and canter attack, 100/70%).

This diagnostic changes only the evaluated flag object's uniform world scale
around its registered pole root. It does not alter the donor GR2, regular
renderer, or default FlagRegistration behavior.
"""

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix  # type: ignore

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
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, default=ROOT / "output/sh2-hobilar/flag-size-ab-20260922")
parser.add_argument("--actions", nargs="+", default=["lc_idle_1", "lc_canter_attack"])
parser.add_argument("--red-cloth", action="store_true")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = parser.parse_args(argv)
OUT = opt.out.resolve()
if OUT.exists() and list(OUT.glob("*.png")):
    raise FileExistsError(OUT)
OUT.mkdir(parents=True, exist_ok=True)
plan = json.loads(PLAN.read_text(encoding="utf8"))
sys.path.insert(0, str(motion.ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402
io_scene_gr2.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
camera = sample.setup_camera(plan)
sample.orbit_camera(camera, plan, 315)
proof.configure_cycles(16)
proof.scene_lighting()
scene = bpy.context.scene
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium High Contrast"
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.render.resolution_x = plan["settings"]["canvasPixels"]
scene.render.resolution_y = plan["settings"]["canvasPixels"]
scene.render.resolution_percentage = 100
outrows = []
for name in opt.actions:
    action = next(a for a in plan["actions"] if a["name"] == name)
    index = action["samplesPerFacing"] // 2
    frame = next(f for f in plan["frames"] if f["action"] == name and
                 f["direction"] == 7 and f["sampleIndex"] == index)
    rider = motion.import_gr2(motion.SH2 / "models/light_cavalry.high.GR2",
                              motion.SH2 / "animations/soldier" / f"{name}.GR2")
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
    scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    registration = FlagRegistration(flag, lance)
    contact = registration.align_current_frame()
    if contact["rootError"] > 0.05:
        raise ValueError(contact)
    proof.set_neutral_materials(groups, TEXTURE, UV_MASK)
    if opt.red_cloth:
        cloth = proof.team_proof.cloth_material("red")
        for obj in flag:
            if obj.type == "MESH":
                obj.data.materials.clear()
                obj.data.materials.append(cloth)
    root, tip = registration._flag_root_tip()
    base_length = (tip - root).length
    base = {obj.name: obj.matrix_world.copy() for obj in flag}
    for scale, slug in ((1.0, "100"), (0.7, "70")):
        change = Matrix.Translation(root) @ Matrix.Scale(scale, 4) @ Matrix.Translation(-root)
        for obj in flag:
            obj.matrix_world = change @ base[obj.name]
        bpy.context.view_layer.update()
        root_now, tip_now = registration._flag_root_tip()
        out = OUT / f"{frame['key']}-flag-{slug}.png"
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        outrows.append({"key": frame["key"], "file": out.name, "flagScale": scale,
                        "sourceFlagRootTipLength": round(base_length, 3),
                        "renderFlagRootTipLength": round((tip_now-root_now).length, 3),
                        "contactError": round((root_now-root).length, 5),
                        "sourceClip": action["flagClip"]})
    sample.remove_group(rider + horse + flag + lance + shield)
(OUT / "manifest.json").write_text(json.dumps({"purpose": "offline cloth scale A/B only",
                                                "frameRows": outrows}, indent=2), encoding="utf8")
print("HOBILAR_FLAG_SIZE_AB=" + str(OUT / "manifest.json"))
