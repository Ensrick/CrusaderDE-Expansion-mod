"""Inspect one native SH2 Hobilar pennant GR2 without opening Blender's UI.

Example:
  blender --background --factory-startup --threads 2 \
    --python scripts/probe-hobilar-flag.py -- --name lc_idle_1_flag

The JSON records every triangle, its UVs, material, coordinates, and skin
weights so the pennant can be separated from any shaft by measured geometry.
"""

import argparse
import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "output/hobilar-gr2-importer"
MODELS = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units\models")

parser = argparse.ArgumentParser()
parser.add_argument("--name", default="lc_idle_1_flag")
parser.add_argument("--output", type=Path, default=None)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
if not args.name.startswith("lc_") or not args.name.endswith("_flag") or not args.name.replace("_", "").isalnum():
    raise ValueError("Expected a Hobilar lc_*_flag basename")
path = MODELS / f"{args.name}.GR2"
if not path.is_file():
    raise FileNotFoundError(path)
if str(ADDON) not in sys.path:
    sys.path.insert(0, str(ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402

io_scene_gr2.register()
before = set(bpy.data.objects)
result = bpy.ops.import_scene.gr2_native(
    filepath=str(path), animation_filepath="", scale=1.0,
    max_meshes=64, load_textures=True, flip_uv_v=True,
)
if "FINISHED" not in result:
    raise RuntimeError(f"Import failed: {result}")

report = {"file": str(path), "objects": []}
for obj in (o for o in bpy.data.objects if o not in before):
    entry = {"name": obj.name, "type": obj.type}
    if obj.type == "ARMATURE":
        entry["bones"] = [
            {"name": b.name, "parent": b.parent.name if b.parent else None,
             "head": list(b.head_local), "tail": list(b.tail_local)}
            for b in obj.data.bones
        ]
        if obj.animation_data and obj.animation_data.action:
            action = obj.animation_data.action
            entry["action"] = {"name": action.name, "frame_range": list(action.frame_range)}
    elif obj.type == "MESH":
        mesh = obj.data
        uv = mesh.uv_layers.active
        entry["materials"] = [
            {"name": mat.name if mat else None,
             "diffuse_color": list(mat.diffuse_color) if mat else None}
            for mat in mesh.materials
        ]
        entry["groups"] = [g.name for g in obj.vertex_groups]
        entry["vertices"] = [
            {"index": v.index, "co": list(v.co),
             "weights": [{"group": obj.vertex_groups[x.group].name, "weight": x.weight}
                         for x in v.groups]}
            for v in mesh.vertices
        ]
        entry["faces"] = [
            {"index": f.index, "verts": list(f.vertices), "material": f.material_index,
             "normal": list(f.normal), "area": f.area,
             "uv": [list(uv.data[i].uv) for i in f.loop_indices] if uv else None}
            for f in mesh.polygons
        ]
        entry["modifiers"] = [
            {"name": m.name, "type": m.type,
             "object": m.object.name if m.type == "ARMATURE" and m.object else None}
            for m in obj.modifiers
        ]
    report["objects"].append(entry)

output = args.output or ROOT / "output/sh2-hobilar/gr2-smoke" / f"{args.name}-geometry.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, indent=2), encoding="utf8")
print("HOBILAR_FLAG_PROBE=" + json.dumps({"output": str(output), "objects": [o["name"] for o in report["objects"]]}))
