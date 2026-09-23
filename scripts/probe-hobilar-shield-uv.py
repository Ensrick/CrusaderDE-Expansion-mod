"""Headless read-only UV/material audit for the SH2 Hobilar shield mesh."""

import argparse
import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "output/hobilar-gr2-importer"
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path,
                    default=ROOT / "output/sh2-hobilar/shield-uv-audit-20260922.json")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = parser.parse_args(argv).out.resolve()
if OUT.exists():
    raise FileExistsError(OUT)
sys.path.insert(0, str(ADDON))
import io_scene_gr2  # type: ignore  # noqa: E402
io_scene_gr2.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
source = SH2 / "models/light_cavalry_shield.GR2"
result = bpy.ops.import_scene.gr2_native(filepath=str(source), animation_filepath="",
                                         scale=1.0, max_meshes=64,
                                         load_textures=True, flip_uv_v=True)
if "FINISHED" not in result:
    raise RuntimeError(result)
report = {"source": str(source), "texture": str(SH2 / "models/light_cavalry.dds"),
          "meshes": []}
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    uv_layer = obj.data.uv_layers.active
    if uv_layer is None:
        raise RuntimeError(f"No UV layer on {obj.name}")
    faces = []
    for polygon in obj.data.polygons:
        coords = [[float(uv_layer.data[i].uv.x), float(uv_layer.data[i].uv.y)]
                  for i in polygon.loop_indices]
        faces.append({"index": polygon.index, "materialIndex": polygon.material_index,
                      "uv": coords, "normal": list(polygon.normal),
                      "center": list(polygon.center)})
    report["meshes"].append({"name": obj.name, "vertexCount": len(obj.data.vertices),
                             "faceCount": len(faces),
                             "materials": [m.name if m else None for m in obj.data.materials],
                             "faces": faces})
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("HOBILAR_SHIELD_UV_AUDIT=" + str(OUT))
