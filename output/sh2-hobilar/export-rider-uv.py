"""Export imported high-detail SH2 light cavalry UV loops for a local template."""

import json
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[2]
addon = root / "output" / "hobilar-gr2-importer"
sys.path.insert(0, str(addon))
import io_scene_gr2

io_scene_gr2.register()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
donor = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units\models\light_cavalry.high.GR2")
result = bpy.ops.import_scene.gr2_native(
    filepath=str(donor), animation_filepath="", scale=1.0,
    max_meshes=64, load_textures=False, flip_uv_v=True,
)
if "FINISHED" not in result:
    raise RuntimeError(result)

meshes = [obj for obj in bpy.data.objects if obj.type == "MESH"]
if len(meshes) != 1 or len(meshes[0].data.polygons) != 1340:
    raise RuntimeError(f"Unexpected rider meshes: {[(obj.name, len(obj.data.polygons)) for obj in meshes]}")
data = []
for obj in meshes:
    mesh = obj.data
    uv = mesh.uv_layers.active
    if uv is None:
        raise RuntimeError(f"No UV layer on {obj.name}")
    faces = []
    for polygon in mesh.polygons:
        faces.append([[float(uv.data[i].uv[0]), float(uv.data[i].uv[1])] for i in polygon.loop_indices])
    data.append({"name": obj.name, "vertices": len(mesh.vertices), "faces": faces})

out = root / "output" / "sh2-hobilar" / "hobilar-rider-high-uv.json"
out.write_text(json.dumps({"source": str(donor), "importerFlipUVV": True, "meshes": data}), encoding="utf-8")
print("UV_EXPORT=" + str(out))
