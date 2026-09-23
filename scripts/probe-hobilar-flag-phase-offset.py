"""Test one pennant-to-lance registration across matched SH2 action frames.

Reports the translation needed to put the flag's rigid root-edge midpoint on
the nearest point of the Prop1 lance line for idle, walk, attack, and death. Headless,
read-only except for an ignored JSON report.
"""

import json
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "output/hobilar-gr2-importer"
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
sys.path.insert(0, str(ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402

io_scene_gr2.register()


def import_gr2(path, animation=None):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path), animation_filepath=str(animation) if animation else "",
        scale=1.0, max_meshes=64, load_textures=False, flip_uv_v=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Import failed: {path}: {result}")
    return [o for o in bpy.data.objects if o not in before]


def flag_root_midpoint(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in objects if o.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Flag imported {len(meshes)} meshes")
    obj = meshes[0].evaluated_get(deps)
    mesh = obj.to_mesh()
    try:
        if len(mesh.vertices) != 22:
            raise RuntimeError(f"Unexpected flag vertex count {len(mesh.vertices)}")
        # The front and back sheet duplicate these two root-edge vertices.
        upper = obj.matrix_world @ mesh.vertices[4].co
        lower = obj.matrix_world @ mesh.vertices[0].co
        return (upper + lower) / 2
    finally:
        obj.to_mesh_clear()


def vec(v):
    return [round(float(x), 3) for x in v]


pairs = (
    ("lc_idle_1", "lc_idle_1_flag"),
    ("lc_walk", "lc_walk_flag"),
    ("lc_stationary_attack", "lc_stationary_atk_flag"),
    ("lc_death", "lc_death_flag"),
)
report = {"method": "matched source-frame sampling; flag root-edge midpoint to nearest point on Prop1 line",
          "actions": []}
for rider_name, flag_name in pairs:
    rider = import_gr2(SH2 / f"models/light_cavalry.high.GR2", SH2 / f"animations/soldier/{rider_name}.GR2")
    flag = import_gr2(SH2 / f"models/{flag_name}.GR2")
    rider_rig = next(o for o in rider if o.type == "ARMATURE")
    flag_rig = next(o for o in flag if o.type == "ARMATURE")
    rider_range = tuple(float(x) for x in rider_rig.animation_data.action.frame_range)
    flag_range = tuple(float(x) for x in flag_rig.animation_data.action.frame_range)
    if rider_name != "lc_idle_1" and rider_range != flag_range:
        raise RuntimeError(f"{rider_name}: unequal ranges {rider_range} vs {flag_range}")
    rows = []
    for phase in (0.0, 0.25, 0.5, 0.75, 1.0):
        # Idle has a donor 39/79 mismatch; same-number frame here isolates
        # registration drift and is explicitly not the final timing policy.
        frame = round(rider_range[0] + phase * (rider_range[1] - rider_range[0]))
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        bone = rider_rig.pose.bones["Bip01 Prop1"]
        head = rider_rig.matrix_world @ bone.head
        direction = (rider_rig.matrix_world @ bone.tail - head).normalized()
        root = flag_root_midpoint(flag)
        on_line = head + direction * (root - head).dot(direction)
        rows.append({"phase": phase, "frame": frame, "riderSocket": vec(head),
                     "socketDirection": vec(direction), "flagRoot": vec(root),
                     "requiredTranslation": vec(on_line - root),
                     "rootDistanceToLine": round((on_line - root).length, 3)})
    report["actions"].append({"rider": rider_name, "flag": flag_name,
                              "riderRange": rider_range, "flagRange": flag_range, "samples": rows})
    for obj in rider + flag:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)

output = ROOT / "output/sh2-hobilar/gr2-smoke/flag-phase-offset.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, indent=2), encoding="utf8")
print("HOBILAR_FLAG_PHASE_OFFSET=" + json.dumps({"output": str(output),
    "actions": [{"rider": a["rider"], "translations": [s["requiredTranslation"] for s in a["samples"]]}
                for a in report["actions"]]}))
