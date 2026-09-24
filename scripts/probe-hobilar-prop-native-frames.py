"""UNIT-05r/05j probe: what frame do the SH2 shield and lance props expect?

Imports the prop GR2s alone and reports their skeletons/vertex groups, then, in the
lc_idle_1 frame-1 scene, compares the current aimed mounts (hobilar_mount / 
mount_lance_forward) with a donor-native "identity in bone space" attachment for
several candidate bones. Measurement only; no renders.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hobilar_scene", ROOT / "scripts/hobilar_scene.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)
_spec2 = importlib.util.spec_from_file_location("shield_closeup",
                                                ROOT / "scripts/render-hobilar-shield-closeup.py")
sc = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(sc)


def describe(objects) -> list:
    rows = []
    for obj in objects:
        row = {"name": obj.name, "type": obj.type, "matrixWorld": [list(r) for r in obj.matrix_world]}
        if obj.type == "ARMATURE":
            row["bones"] = [{"name": b.name, "head": list(b.head_local), "tail": list(b.tail_local)}
                            for b in obj.data.bones]
        if obj.type == "MESH":
            row["vertexGroups"] = [g.name for g in obj.vertex_groups]
            local = [v.co for v in obj.data.vertices]
            row["localMin"] = [min(p[i] for p in local) for i in range(3)]
            row["localMax"] = [max(p[i] for p in local) for i in range(3)]
            row["parent"] = obj.parent.name if obj.parent else None
        rows.append(row)
    return rows


def main() -> None:
    out = ROOT / "output/sh2-hobilar/prop-native-frames-probe.json"
    report = {}
    for action in ("lc_idle_1", "lc_canter", "lc_stationary_attack"):
        scene = hs.HobilarScene(action, 8)
        if action == "lc_idle_1":
            report["shieldImport"] = describe(scene.shield)
            report["lanceImport"] = describe(scene.lance)
        scene.set_phase(Fraction(0))
        entry = {"installed": sc.measure(scene)}
        entry["installed"].pop("shieldInForearmBoneSpace")
        mounted = scene.shield_mesh.matrix_basis.copy()
        for bone in ("Bip01 L Forearm", "Bip01 L Hand"):
            scene.shield_mesh.matrix_world = scene.bone_world(bone)
            bpy.context.view_layer.update()
            m = sc.measure(scene)
            m.pop("shieldInForearmBoneSpace")
            entry[f"identity:{bone}"] = m
        scene.shield_mesh.matrix_basis = mounted
        bpy.context.view_layer.update()
        # Lance: current mount vs identity in Prop1 / R Hand space.
        grip, tip = scene.spear()
        lance_rows = {"installed": {"grip": list(grip), "dir": list((tip - grip).normalized())}}
        for bone in ("Bip01 Prop1", "Bip01 R Hand"):
            world = scene.bone_world(bone)
            lance_rows[f"identity:{bone}"] = {
                "grip": list(world @ Vector((0, 0, 0))),
                "dir": list((world.to_3x3() @ Vector((0, 0, 1))).normalized()),
                "boneAxesWorld": {axis: list((world.to_3x3() @ vec).normalized()) for axis, vec in
                                  (("X", Vector((1, 0, 0))), ("Y", Vector((0, 1, 0))),
                                   ("Z", Vector((0, 0, 1))))}}
        entry["lance"] = lance_rows
        report[action] = entry
        print(f"PROBE {action} done", flush=True)
    out.write_text(json.dumps(report, indent=1, default=list) + "\n", encoding="utf-8")
    print("PROBE_JSON=" + str(out), flush=True)


if __name__ == "__main__":
    main()
