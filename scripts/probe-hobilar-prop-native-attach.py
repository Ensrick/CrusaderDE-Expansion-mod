"""UNIT-05r/05j probe: donor-native prop placement.

The SH2 shield and lance GR2s carry their own skeletons: `Bip01 ... Bip01 L Forearm ->
Object01` and `Bip01 -> Bip01 Prop1 -> LC_lance02`, each prop mesh skinned to its leaf
bone. Playing the rider's action on the prop's own skeleton (bone names match) places
the prop exactly as SH2 would. This probe imports rider, shield and lance each with the
same rider action and compares the natively placed props with the rider's forearm and
Prop1 bones, and with the installed aimed mounts. Measurement only; no renders.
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

ACTIONS = ("lc_idle_1", "lc_walk", "lc_canter", "lc_canter_lance_down", "lc_stationary_attack")


def mesh_points(obj) -> list[Vector]:
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ v.co for v in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def main() -> None:
    out = ROOT / "output/sh2-hobilar/prop-native-attach-probe.json"
    hs.register_importer()
    job, plan, actions = hs.frozen_sources()
    report = {}
    for name in ACTIONS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        files, geometry = plan["donorFiles"][name], plan["geometry"]
        anim = Path(files["rider"]["path"])
        rider = hs.motion.import_gr2(Path(geometry["rider"]["path"]), anim)
        shield = hs.motion.import_gr2(Path(geometry["shield"]["path"]), anim)
        lance = hs.motion.import_gr2(Path(geometry["lance"]["path"]), anim)
        rigs = {"rider": hs.motion.rig_of(rider, "rider"), "shield": hs.motion.rig_of(shield, "shield"),
                "lance": hs.motion.rig_of(lance, "lance")}
        timelines = {k: hs.sample.assign_action(r, repeats=2 if name == "lc_idle_1" else 1)
                     for k, r in rigs.items() if r.animation_data and r.animation_data.action}
        shield_mesh = next(o for o in shield if o.type == "MESH")
        lance_mesh = next(o for o in lance if o.type == "MESH")
        rows = []
        for k in range(0, 9):
            f = Fraction(k, 8)
            t = Fraction(1) + 100 * f
            whole = t.numerator // t.denominator
            bpy.context.scene.frame_set(whole, subframe=float(t - whole))
            bpy.context.view_layer.update()
            rr = rigs["rider"]
            elbow = rr.matrix_world @ rr.pose.bones["Bip01 L Forearm"].head
            wrist = rr.matrix_world @ rr.pose.bones["Bip01 L Hand"].head
            prop1 = rr.matrix_world @ rr.pose.bones["Bip01 Prop1"].head
            rhand = rr.matrix_world @ rr.pose.bones["Bip01 R Hand"].head
            sp = mesh_points(shield_mesh)
            lp = mesh_points(lance_mesh)
            centre = sum(sp, Vector()) / len(sp)
            # Lance axis from its long local Z extreme vertices.
            local = [v.co for v in lance_mesh.data.vertices]
            i_tip = max(range(len(local)), key=lambda i: local[i].z)
            i_butt = min(range(len(local)), key=lambda i: local[i].z)
            axis = (lp[i_tip] - lp[i_butt]).normalized()
            # Grip = point on the lance axis nearest the rider's R hand.
            a = lp[i_butt]
            s = (rhand - a).dot(axis)
            grip = a + axis * s
            u = (wrist - elbow).normalized()
            # shield plane normal by PCA-lite: thin local axis through current skinning.
            ext = [max(p[i] for p in [v.co for v in shield_mesh.data.vertices]) -
                   min(p[i] for p in [v.co for v in shield_mesh.data.vertices]) for i in range(3)]
            thin = ext.index(min(ext))
            # local thin axis -> world using three evaluated points is unreliable; use bone.
            ob = rigs["shield"].pose.bones["Object01"]
            m = rigs["shield"].matrix_world @ ob.matrix @ \
                rigs["shield"].data.bones["Object01"].matrix_local.inverted()
            normal = (m.to_3x3() @ Vector([1.0 if i == thin else 0.0 for i in range(3)])).normalized()
            seg = wrist - elbow
            tt = max(0.0, min(1.0, (centre - elbow).dot(seg) / seg.length_squared))
            rows.append({
                "fraction": [f.numerator, f.denominator],
                "shieldCentre": list(centre),
                "shieldCentreToForearmAxis": (centre - (elbow + seg * tt)).length,
                "shieldCentreForearmParam": tt,
                "shieldNearestToElbowWrist": [min((p - elbow).length for p in sp),
                                              min((p - wrist).length for p in sp)],
                "forearmToShieldPlaneAngleDegrees": math.degrees(math.asin(min(1, abs(u.dot(normal))))),
                "lanceDir": list(axis),
                "lanceElevationDegrees": math.degrees(math.asin(max(-1, min(1, axis.z)))),
                "lanceHeadingDegrees": math.degrees(math.atan2(axis.x, -axis.y)),
                "lanceTip": list(lp[i_tip]), "lanceGripNearRHand": list(grip),
                "rHandToLanceAxis": (rhand - grip).length, "prop1ToLanceAxis": (prop1 - (a + axis * (prop1 - a).dot(axis))).length,
                "lanceTipZ": lp[i_tip].z})
        report[name] = {"timelines": timelines, "rows": rows}
        r0 = rows[0]
        print(f"NATIVE {name}: shieldAxisDist={r0['shieldCentreToForearmAxis']:.1f} "
              f"angle={r0['forearmToShieldPlaneAngleDegrees']:.1f} lanceEl="
              + ",".join(f"{r['lanceElevationDegrees']:.0f}" for r in rows)
              + " hd=" + ",".join(f"{r['lanceHeadingDegrees']:.0f}" for r in rows)
              + f" handAxis={max(r['rHandToLanceAxis'] for r in rows):.1f}", flush=True)
    out.write_text(json.dumps(report, indent=1, default=list) + "\n", encoding="utf-8")
    print("NATIVE_JSON=" + str(out), flush=True)


if __name__ == "__main__":
    main()
