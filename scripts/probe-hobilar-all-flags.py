"""Check topology/material selection of all 13 SH2 Hobilar flag GR2s.

Headless Blender diagnostic. Writes a small ignored JSON inventory.
"""

import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "output/hobilar-gr2-importer"))
import io_scene_gr2  # type: ignore  # noqa: E402

io_scene_gr2.register()
MODELS = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units\models")
rows = []
for path in sorted(MODELS.glob("lc_*_flag.GR2")):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path), animation_filepath="", scale=1.0,
        max_meshes=64, load_textures=False, flip_uv_v=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Import failed: {path}")
    objects = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in objects if o.type == "MESH"]
    rigs = [o for o in objects if o.type == "ARMATURE"]
    if len(meshes) != 1 or len(rigs) != 1:
        raise RuntimeError(f"Unexpected object count: {path}: meshes={len(meshes)} rigs={len(rigs)}")
    mesh = meshes[0]
    counts = {str(i): sum(face.material_index == i for face in mesh.data.polygons)
              for i in range(len(mesh.data.materials))}
    action = rigs[0].animation_data.action if rigs[0].animation_data else None
    rows.append({"file": path.name, "mesh": mesh.name, "verts": len(mesh.data.vertices),
                 "faces": len(mesh.data.polygons), "materials": [m.name if m else None for m in mesh.data.materials],
                 "faceCountsByMaterial": counts,
                 "actionRange": list(action.frame_range) if action else None})
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)

out = ROOT / "output/sh2-hobilar/gr2-smoke/all-flag-topologies.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(rows, indent=2), encoding="utf8")
print("HOBILAR_ALL_FLAGS=" + json.dumps({"output": str(out), "rows": rows}))
