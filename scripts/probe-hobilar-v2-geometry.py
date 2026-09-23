"""Read-only hidden Blender probe for v2 pennant UV/shaft and rider boot geometry.

Writes one bounded JSON file. It does not render or modify donor GR2 files,
the frozen first-pass target job, the game, or the desktop.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import bpy  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("hobilar_v2_probe_helpers",
                                              ROOT / "scripts/render-hobilar-knight-target.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
motion, sample = target.motion, target.sample


def vec(values) -> list[float]:
    return [round(float(v), 5) for v in values]


def bounds(points) -> list[list[float]] | None:
    if not points:
        return None
    return [vec(min(point[i] for point in points) for i in range(3)),
            vec(max(point[i] for point in points) for i in range(3))]


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    if target.base.game_running():
        raise RuntimeError("SHCDE is running; defer even read-only Blender import")
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    models = motion.SH2 / "models"
    rider = motion.import_gr2(models / "light_cavalry.high.GR2",
                              motion.SH2 / "animations/soldier/lc_idle_1.GR2")
    flag = motion.import_gr2(models / "lc_idle_1_flag.GR2")
    lance = motion.import_gr2(models / "light_cavalry_lance.GR2")
    rig = motion.rig_of(rider, "rider")
    rider_mesh = next(obj for obj in rider if obj.type == "MESH")
    flag_mesh = next(obj for obj in flag if obj.type == "MESH")
    lance_mesh = next(obj for obj in lance if obj.type == "MESH")
    sample.assign_action(rig, repeats=2)
    sample.assign_action(motion.rig_of(flag, "flag"))
    bpy.context.scene.frame_set(1)
    rider_groups = [group.name for group in rider_mesh.vertex_groups]
    foot_like = [name for name in rider_groups if any(term in name.lower()
                 for term in ("foot", "toe", "calf", "shin", "ankle"))]
    group_points: dict[str, list] = {name: [] for name in foot_like}
    group_members: dict[str, list] = {name: [] for name in foot_like}
    dominant = Counter()
    vertex_rows = []
    for vertex in rider_mesh.data.vertices:
        weights = sorted(((rider_groups[assignment.group], assignment.weight)
                          for assignment in vertex.groups), key=lambda item: item[1], reverse=True)
        dominant[weights[0][0] if weights else "UNWEIGHTED"] += 1
        for name, weight in weights:
            if name in group_points and weight >= 0.25:
                group_points[name].append(vertex.co)
                group_members[name].append(vertex.index)
        if any(name in foot_like for name, weight in weights if weight >= 0.25):
            vertex_rows.append({"index": vertex.index, "co": vec(vertex.co),
                                "weights": [[name, round(float(weight), 4)] for name, weight in weights]})
    foot_bones = []
    for bone in rig.pose.bones:
        if any(term in bone.name.lower() for term in ("foot", "toe", "calf", "shin", "ankle")):
            foot_bones.append({"name": bone.name, "head": vec(bone.head), "tail": vec(bone.tail)})
    uv = flag_mesh.data.uv_layers.active
    if uv is None:
        raise RuntimeError("Flag mesh has no UV layer")
    flag_faces = []
    for polygon in flag_mesh.data.polygons:
        flag_faces.append({
            "index": polygon.index, "vertices": list(polygon.vertices),
            "uv": [vec(uv.data[loop].uv) for loop in polygon.loop_indices],
            "normal": vec(polygon.normal), "materialIndex": polygon.material_index,
        })
    report = {
        "schema": "hobilar-v2-geometry-uv-probe-v1",
        "status": "read-only donor geometry; no render, edit, game or atlas",
        "rider": {
            "mesh": rider_mesh.name, "vertices": len(rider_mesh.data.vertices),
            "faces": len(rider_mesh.data.polygons),
            "bounds": bounds([vertex.co for vertex in rider_mesh.data.vertices]),
            "materialSlots": [material.name if material else None for material in rider_mesh.data.materials],
            "smoothFaces": sum(polygon.use_smooth for polygon in rider_mesh.data.polygons),
            "dominantGroupCounts": dict(dominant), "footLikeGroups": foot_like,
            "footGroupBounds": {name: bounds(points) for name, points in group_points.items()},
            "footGroupVertexIds": group_members, "footBones": foot_bones,
            "footCandidateVertices": vertex_rows,
        },
        "flag": {
            "mesh": flag_mesh.name, "vertices": len(flag_mesh.data.vertices),
            "faces": len(flag_mesh.data.polygons), "bounds": bounds([v.co for v in flag_mesh.data.vertices]),
            "materialSlots": [material.name if material else None for material in flag_mesh.data.materials],
            "smoothFaces": sum(polygon.use_smooth for polygon in flag_mesh.data.polygons),
            "vertexPositions": [{"index": v.index, "co": vec(v.co)} for v in flag_mesh.data.vertices],
            "facesUv": flag_faces,
        },
        "lance": {
            "mesh": lance_mesh.name, "vertices": len(lance_mesh.data.vertices),
            "faces": len(lance_mesh.data.polygons), "bounds": bounds([v.co for v in lance_mesh.data.vertices]),
            "vertexPositions": [{"index": v.index, "co": vec(v.co)} for v in lance_mesh.data.vertices],
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_V2_GEOMETRY_PROBE=" + str(out))


if __name__ == "__main__":
    main()
