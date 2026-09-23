"""Validate per-frame Hobilar pennant attachment on four donor actions.

Headless Blender diagnostic. The shaft moves with rider Prop1; flag geometry is
registered to a measured shaft point without accumulating object transforms.
"""

import argparse
import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "output/hobilar-gr2-importer"))
import hobilar_flag_mount  # noqa: E402
import io_scene_gr2  # type: ignore  # noqa: E402

io_scene_gr2.register()
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
parser = argparse.ArgumentParser()
parser.add_argument("--rotate-trailing", action="store_true", help="Force cloth axis to trail lance; known to spike in some attacks")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def import_gr2(path, animation=None):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path), animation_filepath=str(animation) if animation else "",
        scale=1.0, max_meshes=64, load_textures=False, flip_uv_v=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Failed {path}: {result}")
    return [o for o in bpy.data.objects if o not in before]


pairs = (
    ("lc_idle_1", "lc_idle_1_flag"),
    ("lc_walk", "lc_walk_flag"),
    ("lc_stationary_attack", "lc_stationary_atk_flag"),
    ("lc_death", "lc_death_flag"),
)
report = {"method": "native GR2 rider + lance + per-action flag; mount lance on Prop1 and register pennant every frame",
          "rotateTrailing": args.rotate_trailing,
          "actions": []}
for rider_name, flag_name in pairs:
    rider = import_gr2(SH2 / "models/light_cavalry.high.GR2", SH2 / f"animations/soldier/{rider_name}.GR2")
    lance = import_gr2(SH2 / "models/light_cavalry_lance.GR2")
    flag = import_gr2(SH2 / f"models/{flag_name}.GR2")
    rig = next(o for o in rider if o.type == "ARMATURE")
    scene = bpy.context.scene
    start, end = tuple(float(v) for v in rig.animation_data.action.frame_range)
    scene.frame_set(round(start))
    mount_info = hobilar_flag_mount.mount_lance_forward(rig, lance)
    registration = hobilar_flag_mount.FlagRegistration(flag, lance)
    samples = []
    # Sample in non-monotonic order as well to prove restore-then-place logic.
    for phase in (0.0, 0.5, 1.0, 0.25, 0.75):
        frame = round(start + phase * (end - start))
        scene.frame_set(frame)
        sample = registration.align_current_frame(rotate_trailing=args.rotate_trailing)
        sample["phase"] = phase
        samples.append(sample)
    report["actions"].append({"rider": rider_name, "flag": flag_name,
                              "mount": mount_info, "range": [start, end],
                              "samples": samples})
    for obj in rider + lance + flag:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)

output = ROOT / "output/sh2-hobilar/gr2-smoke" / (
    "flag-registered-motion-forced-trailing.json" if args.rotate_trailing
    else "flag-registered-motion-translation-only.json")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, indent=2), encoding="utf8")
print("HOBILAR_FLAG_REGISTERED_MOTION=" + json.dumps({
    "output": str(output),
    "actions": [{"rider": a["rider"],
                 "maxRootError": max(s["rootError"] for s in a["samples"]),
                 "minTrailingDot": min(s["clothTrailingDot"] for s in a["samples"]),
                 "maxRotationDegrees": max(s["rigidRotationDegrees"] for s in a["samples"])}
                for a in report["actions"]]}))
