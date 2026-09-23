"""Measure Hobilar animated pennant against its mounted lance at donor frame 12.

This is a headless diagnostic only. No render and no game files are changed.
"""

import json
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "output/hobilar-gr2-importer"
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
sys.path.insert(0, str(ADDON))
sys.path.insert(0, str(ROOT))
import io_scene_gr2  # type: ignore  # noqa: E402
import hobilar_mount  # noqa: E402

io_scene_gr2.register()


def import_gr2(path, animation=None):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path), animation_filepath=str(animation) if animation else "",
        scale=1.0, max_meshes=64, load_textures=False, flip_uv_v=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Could not import {path}: {result}")
    return [obj for obj in bpy.data.objects if obj not in before]


def evaluated_points(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    points = []
    for original in objects:
        if original.type != "MESH":
            continue
        obj = original.evaluated_get(deps)
        mesh = obj.to_mesh()
        try:
            points.extend((v.index, obj.matrix_world @ v.co) for v in mesh.vertices)
        finally:
            obj.to_mesh_clear()
    return points


def vec(v):
    return [round(float(x), 4) for x in v]


def bounds(points):
    return [vec([min(v[i] for _, v in points) for i in range(3)]),
            vec([max(v[i] for _, v in points) for i in range(3)])]


models = SH2 / "models"
rider = import_gr2(models / "light_cavalry.high.GR2", SH2 / "animations/soldier/lc_idle_1.GR2")
flag = import_gr2(models / "lc_idle_1_flag.GR2")
lance = import_gr2(models / "light_cavalry_lance.GR2")
rig = next(obj for obj in rider if obj.type == "ARMATURE")
flag_rig = next(obj for obj in flag if obj.type == "ARMATURE")
report = {"source": "native imported SH2 meshes/animations", "frames": []}
for frame in (1, 12, 39, 79):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    socket = rig.pose.bones["Bip01 Prop1"]
    head = rig.matrix_world @ socket.head
    tail = rig.matrix_world @ socket.tail
    direction = (tail - head).normalized()
    flag_points = evaluated_points(flag)
    lance_points = evaluated_points(lance)
    # Indices 4/19 and 0/20 are the doubled front/back vertices of the
    # y-nearest cloth edge, which is rigid under the idle flag animation.
    root_top = [v for i, v in flag_points if i in (4, 19)]
    root_bottom = [v for i, v in flag_points if i in (0, 20)]
    cloth_root_top = sum(root_top, Vector()) / len(root_top)
    cloth_root_bottom = sum(root_bottom, Vector()) / len(root_bottom)
    cloth_root = (cloth_root_top + cloth_root_bottom) / 2
    along = (cloth_root.y - head.y) / direction.y
    lance_at_same_y = head + along * direction
    flag_bone = flag_rig.pose.bones.get("Bone05")
    row = {
        "frame": frame,
        "socketHead": vec(head),
        "socketTail": vec(tail),
        "socketDirection": vec(direction),
        "flagRootTop": vec(cloth_root_top),
        "flagRootBottom": vec(cloth_root_bottom),
        "flagRootMidpoint": vec(cloth_root),
        "lanceCenterlineAtRootY": vec(lance_at_same_y),
        "translationToLanceCenterline": vec(lance_at_same_y - cloth_root),
        "flagBone05Head": vec(flag_rig.matrix_world @ flag_bone.head) if flag_bone else None,
        "flagBounds": bounds(flag_points),
        "lanceNativeBounds": bounds(lance_points),
        "nearestFlagVertexToSocket": round(min((v - head).length for _, v in flag_points), 4),
        "rootMidpointOffsetToSocket": vec(head - cloth_root),
        "rootMidpointDistanceToSocketLine": round(((cloth_root - head) - direction * (cloth_root - head).dot(direction)).length, 4),
    }
    report["frames"].append(row)

# Point the native lance's +Z spearhead toward the horse's forward direction,
# opposite the imported Prop1 head-to-tail vector (the first render proved
# +Prop1 made the spearhead face behind the horse).
bpy.context.scene.frame_set(12)
bone = rig.pose.bones["Bip01 Prop1"]
head = rig.matrix_world @ bone.head
direction = (rig.matrix_world @ bone.tail - head).normalized()
placement = Matrix.Translation(head) @ Vector((0, 0, 1)).rotation_difference(-direction).to_matrix().to_4x4()
for obj in lance:
    if obj.type == "MESH":
        obj.matrix_world = placement @ obj.matrix_world
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = "Bip01 Prop1"
        obj.matrix_parent_inverse = (rig.matrix_world @ bone.matrix).inverted()
bpy.context.view_layer.update()
mounted = evaluated_points(lance)
registration = Vector(report["frames"][1]["translationToLanceCenterline"])
for obj in flag:
    if obj.parent is None:
        obj.matrix_world = Matrix.Translation(registration) @ obj.matrix_world
bpy.context.view_layer.update()
registered = dict(evaluated_points(flag))
root_after = (registered[0] + registered[4]) / 2

# Intersect actual lance triangles with a Y plane at the cloth root. This
# checks the visible shaft surface rather than assuming Prop1 is its center.
sections = []
deps = bpy.context.evaluated_depsgraph_get()
for original in lance:
    if original.type != "MESH":
        continue
    obj = original.evaluated_get(deps)
    mesh = obj.to_mesh()
    try:
        world_verts = [obj.matrix_world @ v.co for v in mesh.vertices]
        for face in mesh.polygons:
            ids = list(face.vertices)
            for a, b in zip(ids, ids[1:] + ids[:1]):
                va, vb = world_verts[a], world_verts[b]
                if (va.y - root_after.y) * (vb.y - root_after.y) > 0 or abs(vb.y - va.y) < 1e-8:
                    continue
                t = (root_after.y - va.y) / (vb.y - va.y)
                if 0 <= t <= 1:
                    sections.append(va.lerp(vb, t))
    finally:
        obj.to_mesh_clear()
sections = list({tuple(round(v[i], 4) for i in range(3)): v for v in sections}.values())
section_center = sum(sections, Vector()) / len(sections) if sections else None
lance_mesh = next(obj for obj in lance if obj.type == "MESH")
local_anchor = lance_mesh.matrix_world.inverted() @ section_center if section_center else None
report["mountedLanceAtFrame12"] = {
    "bounds": bounds(mounted),
    "rootMidpointNearestVertexDistance": round(min((v - Vector(report["frames"][1]["flagRootMidpoint"])).length for _, v in mounted), 4),
    "flagRootAfterLineRegistration": vec(root_after),
    "shaftSectionCountAtFlagY": len(sections),
    "shaftSectionCenterAtFlagY": vec(section_center) if section_center else None,
    "shaftSectionCenterInLanceLocal": vec(local_anchor) if local_anchor else None,
    "rootToShaftSectionCenter": round((root_after - section_center).length, 4) if section_center else None,
    "shaftSectionPoints": [vec(v) for v in sections],
}

output = ROOT / "output/sh2-hobilar/gr2-smoke/flag-attach-frame12.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, indent=2), encoding="utf8")
print("HOBILAR_FLAG_ATTACH=" + json.dumps({"output": str(output), "frame12": report["frames"][1], "mountedLanceAtFrame12": report["mountedLanceAtFrame12"]}))
