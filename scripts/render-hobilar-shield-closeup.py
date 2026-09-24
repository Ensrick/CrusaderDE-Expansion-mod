"""UNIT-05r: close-up renders and forearm-attachment measurement of the Hobilar shield.

Offline diagnostic only. Rebuilds the installed 0.8.32 assembly (frozen v2 rider,
horse, shield mount; UNIT-05l upright carry spear for idle/walk/canter, installed
Z135 ground-cleared spear for lc_stationary_attack). For each pose it measures the
shield against the rider's left forearm (elbow = `Bip01 L Forearm` head, wrist =
`Bip01 L Hand` head) and renders:

* a 4x close-up (ortho 244 vs the sprite's 976, same 30-degree camera, lights
  co-orbited) centred on the shield, and
* the full 512 px sprite-scale frame for a native-scale crop.

`--correction` additionally applies ONE proposed bone-space shield transform (built
from the lc_idle_1 frame-1 forearm) to every pose, re-measures and renders the
close-ups. Nothing is rebaked, packed or installed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hobilar_scene", ROOT / "scripts/hobilar_scene.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)

POSES = (("lc_idle_1", Fraction(0)), ("lc_walk", Fraction(1, 4)), ("lc_canter", Fraction(1, 2)),
         ("lc_stationary_attack", Fraction(4, 17)), ("lc_stationary_attack", Fraction(12, 17)))
# Turntable degrees = donor directions 0..3: front, front-left, left broadside, rear-left.
# The horse faces model -Y; rider's left is +X; turntable 90 puts the camera on +X.
TURNTABLES = (0, 45, 90, 135)
CLOSE_ORTHO = 244.0  # 976 / 4 -> 4x sprite scale
ELBOW, WRIST = "Bip01 L Forearm", "Bip01 L Hand"
CENTRE_PARAM = 0.7
RIM_OFFSET = 0.0


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--correction", action="store_true")
    parser.add_argument("--correction-mode", choices=("native", "centred"), default="native",
                        help="native = SH2 prop frame == Bip01 L Forearm frame (identity); "
                             "centred = heuristic boss-over-forearm placement")
    parser.add_argument("--no-render", action="store_true", help="Measure only")
    parser.add_argument("--native-offsets", default="0",
                        help="native mode: outward offsets along the shield normal to try, e.g. 0,2,4")
    return parser.parse_args(argv)


def arm_vertices(scene: "hs.HobilarScene", positions: list[Vector]) -> list[Vector]:
    mesh = scene.rider_mesh
    names = {index: group.name for index, group in enumerate(mesh.vertex_groups)}
    chosen = []
    for index, vertex in enumerate(mesh.data.vertices):
        weight = sum(g.weight for g in vertex.groups if names[g.group] in (ELBOW, WRIST))
        if weight >= 0.5:
            chosen.append(positions[index])
    return chosen


def shield_frame(scene: "hs.HobilarScene") -> dict:
    """Shield plane from its own thin local axis; sign so the normal faces away from the torso."""
    local = [v.co for v in scene.shield_mesh.data.vertices]
    extents = [max(p[i] for p in local) - min(p[i] for p in local) for i in range(3)]
    thin = extents.index(min(extents))
    axis_local = Vector([1.0 if i == thin else 0.0 for i in range(3)])
    world = scene.shield_mesh.matrix_world
    normal = (world.to_3x3() @ axis_local).normalized()
    points = scene.evaluated_vertices(scene.shield_mesh)
    centre = sum(points, Vector()) / len(points)
    chest = scene.bone_head("Bip01 Spine1")
    if normal.dot(centre - chest) < 0:
        normal = -normal
    offsets = [(p - centre).dot(normal) for p in points]
    radius = max(((p - centre) - normal * (p - centre).dot(normal)).length for p in points)
    return {"thinLocalAxis": "XYZ"[thin], "localExtents": extents, "normal": normal,
            "centre": centre, "origin": world @ Vector((0, 0, 0)), "points": points,
            "backOffset": min(offsets), "frontOffset": max(offsets), "radius": radius}


def segment_distance(point: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    t = max(0.0, min(1.0, (point - a).dot(ab) / ab.length_squared))
    return (point - (a + ab * t)).length, t


def measure(scene: "hs.HobilarScene") -> dict:
    elbow, wrist = scene.bone_head(ELBOW), scene.bone_head(WRIST)
    axis = wrist - elbow
    u = axis.normalized()
    rider_points = scene.evaluated_vertices(scene.rider_mesh)
    arm = arm_vertices(scene, rider_points)
    sf = shield_frame(scene)
    n, c = sf["normal"], sf["centre"]
    polys = [list(p.vertices) for p in scene.shield_mesh.data.polygons]
    bvh = BVHTree.FromPolygons(sf["points"], polys)
    gaps, inside = [], []
    for point in arm:
        nearest = bvh.find_nearest(point)
        gaps.append(nearest[3])
        depth = (point - c).dot(n) - sf["backOffset"]
        planar = ((point - c) - n * (point - c).dot(n)).length
        if depth > 0 and planar < sf["radius"] * 0.95:
            inside.append(depth)
    through = 0
    for point in arm:
        # A forearm vertex seen through the shell: a ray from it toward the torso side (-n)
        # meets the shield, i.e. the vertex pokes out in front of the painted face.
        hit = bvh.ray_cast(point, -n)
        if hit[0] is not None and (point - hit[0]).dot(n) > 0.05:
            through += 1
    radii = [segment_distance(p, elbow, wrist)[0] for p in arm]
    strap_axis_distance, strap_t = segment_distance(sf["origin"], elbow, wrist)
    centre_axis_distance, centre_t = segment_distance(c, elbow, wrist)
    mid = elbow + axis * 0.5
    back_plane_to_axis = [((p - c).dot(n) - sf["backOffset"]) for p in (elbow, mid, wrist)]
    hand = scene.bone_head(WRIST)
    return {
        "elbow": list(elbow), "wrist": list(wrist), "forearmLength": axis.length,
        "forearmRadiusMedian": statistics.median(radii) if radii else None,
        "armVertexCount": len(arm),
        "shieldNormal": list(n), "shieldCentre": list(c), "shieldStrapOrigin": list(sf["origin"]),
        "shieldRadius": sf["radius"], "shieldThickness": sf["frontOffset"] - sf["backOffset"],
        "forearmToShieldPlaneAngleDegrees": math.degrees(math.asin(min(1.0, abs(u.dot(n))))),
        # Signed distance of elbow/mid/wrist from the shield's BACK plane: negative = arm
        # behind the shield (the correct side), positive = arm inside or in front of it.
        "backPlaneToElbowMidWrist": back_plane_to_axis,
        "armSurfaceMinGapToShield": min(gaps) if gaps else None,
        "armSurfaceMedianGapToShield": statistics.median(gaps) if gaps else None,
        "armVerticesPenetratingShield": len(inside),
        "armVerticesThroughShell": through,
        "armMaxPenetrationDepth": max(inside) if inside else 0.0,
        "strapOriginToForearmAxis": strap_axis_distance, "strapOriginForearmParam": strap_t,
        "shieldCentreToForearmAxis": centre_axis_distance, "shieldCentreForearmParam": centre_t,
        "handToShieldSurface": bvh.find_nearest(hand)[3],
        "shieldInForearmBoneSpace": [list(row) for row in
                                     (scene.bone_world(ELBOW).inverted() @ scene.shield_mesh.matrix_world)],
    }


def proposed_bone_space(scene: "hs.HobilarScene") -> tuple[Matrix, dict]:
    """One rigid correction in forearm-bone space (v2, centre-strapped).

    v1 kept the donor strap origin (13u in from the rim) and put the RIM plane one arm
    radius off the forearm; on this 28.8u-deep domed shield that left a 15u air gap.
    v2 centres the shield boss over the forearm at CENTRE_PARAM (elbow 0 -> wrist 1),
    makes the rim plane parallel to the forearm and puts it RIM_OFFSET from the forearm
    axis, so the forearm sits inside the dome's hollow the way a strapped round shield
    is carried. Outward side and in-plane orientation are kept."""
    elbow, wrist = scene.bone_head(ELBOW), scene.bone_head(WRIST)
    u = (wrist - elbow).normalized()
    rider_points = scene.evaluated_vertices(scene.rider_mesh)
    arm = arm_vertices(scene, rider_points)
    radius = statistics.median(segment_distance(p, elbow, wrist)[0] for p in arm)
    sf = shield_frame(scene)
    n = sf["normal"]
    n_new = (n - u * n.dot(u)).normalized()
    turn = n.rotation_difference(n_new).to_matrix().to_4x4()
    world = scene.shield_mesh.matrix_world
    centre = sf["centre"]
    rotated = Matrix.Translation(centre) @ turn @ Matrix.Translation(-centre) @ world
    points = [rotated @ v.co for v in scene.shield_mesh.data.vertices]
    new_centre = sum(points, Vector()) / len(points)
    back = min((p - new_centre).dot(n_new) for p in points)
    anchor = elbow + (wrist - elbow) * CENTRE_PARAM
    target_centre = anchor + n_new * (RIM_OFFSET - back)
    corrected = Matrix.Translation(target_centre - new_centre) @ rotated
    bone_space = scene.bone_world(ELBOW).inverted() @ corrected
    return bone_space, {"forearmRadius": radius, "rimOffsetFromForearmAxis": RIM_OFFSET,
                        "centreParam": CENTRE_PARAM,
                        "normalTiltRemovedDegrees": math.degrees(n.angle(n_new)),
                        "centreMove": (target_centre - centre).length}


def apply_bone_space(scene: "hs.HobilarScene", bone_space: Matrix) -> None:
    scene.shield_mesh.matrix_world = scene.bone_world(ELBOW) @ bone_space
    bpy.context.view_layer.update()


def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    if not out.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) or \
            not out.name.startswith("shield-closeup-"):
        raise ValueError("Use output/sh2-hobilar/shield-closeup-*")
    if out.exists():
        raise FileExistsError(out)
    if hs.base.game_running():
        raise RuntimeError("SHCDE is running")
    out.mkdir(parents=True)
    rows, correction, correction_info, corrections = [], None, None, []
    for action_name in dict.fromkeys(name for name, _ in POSES):
        if hs.base.game_running():
            raise RuntimeError("SHCDE started")
        scene = hs.HobilarScene(action_name, opt.samples)
        for obj in scene.flag:
            obj.hide_render = True
        mounted = scene.shield_mesh.matrix_basis.copy()
        if action_name == "lc_idle_1" and opt.correction:
            scene.set_phase(Fraction(0))
            if opt.correction_mode == "native":
                local = [v.co for v in scene.shield_mesh.data.vertices]
                ext = [max(q[i] for q in local) - min(q[i] for q in local) for i in range(3)]
                thin = ext.index(min(ext))
                axis = Vector([1.0 if i == thin else 0.0 for i in range(3)])
                world = scene.bone_world(ELBOW)
                centre = world @ (sum(local, Vector()) / len(local))
                sign = 1.0 if (world.to_3x3() @ axis).dot(centre - scene.bone_head("Bip01 Spine1")) > 0 else -1.0
                offsets = [float(v) for v in opt.native_offsets.split(",")]
                corrections = [(f"native+{o:g}", Matrix.Translation(axis * sign * o)) for o in offsets]
                correction = corrections[0][1]
                correction_info = {"mode": "native", "forearmRadius": None, "offsets": offsets,
                                   "description": "shield-local frame == Bip01 L Forearm bone frame, "
                                                  "pushed out along the shield normal by each offset"}
            else:
                correction, correction_info = proposed_bone_space(scene)
                correction_info["mode"] = "centred"
        for name, fraction in POSES:
            if name != action_name:
                continue
            scene.set_phase(fraction)
            if action_name == "lc_stationary_attack":
                spear = hs.art.lift_lance_about_grip(scene.lance, 135.0)
            else:
                spear = hs.carry.set_carry(scene.lance)
            label = f"{action_name.removeprefix('lc_')}-q{fraction.numerator:02d}-{fraction.denominator:02d}"
            if correction is None:
                variants = [("installed", None)]
            elif opt.correction_mode == "native":
                variants = [("installed", None)] + [
                    ("corrected" if i == len(corrections) - 1 else name, m)
                    for i, (name, m) in enumerate(corrections)]
            else:
                variants = [("installed", None), ("corrected", correction)]
            for variant, bone_space in variants:
                if bone_space is not None:
                    apply_bone_space(scene, bone_space)
                else:
                    # The shield is bone-parented; re-evaluate its pose-driven matrix.
                    bpy.context.view_layer.update()
                row = {"pose": label, "action": action_name,
                       "fraction": [fraction.numerator, fraction.denominator],
                       "variant": variant, "spearRotationDegrees": spear.get("rotationDegrees"),
                       "measure": measure(scene), "images": {}}
                if not opt.no_render:
                    for degrees in TURNTABLES:
                        focus = (Vector(row["measure"]["shieldCentre"]) +
                                 Vector(row["measure"]["elbow"])) / 2
                        scene.orbit(degrees, focus=focus, ortho_scale=CLOSE_ORTHO)
                        close = out / f"{label}-{variant}-t{degrees:03d}-close4x.png"
                        hs.base.render_png(close)
                        row["images"][f"close{degrees}"] = close.name
                        if variant == "installed":
                            scene.orbit(degrees)
                            full = out / f"{label}-{variant}-t{degrees:03d}-sprite1x.png"
                            hs.base.render_png(full)
                            row["images"][f"sprite{degrees}"] = full.name
                            # projected shield/elbow pixel in the 1x frame, for cropping
                            from bpy_extras.object_utils import world_to_camera_view  # type: ignore
                            p = world_to_camera_view(bpy.context.scene, scene.camera,
                                                     Vector(row["measure"]["shieldCentre"]))
                            row["images"][f"sprite{degrees}Focus"] = [p.x * 512, (1 - p.y) * 512]
                if bone_space is not None:
                    # restore the parented pose for the next pose's installed variant
                    scene.shield_mesh.matrix_basis = mounted.copy()
                    scene.set_phase(fraction)
                rows.append(row)
                m = row["measure"]
                print(f"HOBILAR_SHIELD={label} {variant} angle={m['forearmToShieldPlaneAngleDegrees']:.1f} "
                      f"gap={m['armSurfaceMinGapToShield']:.2f} pen={m['armVerticesPenetratingShield']} "
                      f"strap={m['strapOriginToForearmAxis']:.1f}", flush=True)
    manifest = {"schema": "hobilar-shield-closeup-v1",
                "status": "offline diagnostic only; no rebake/atlas/install",
                "installedBaseline": "0.8.32 hobilar-knight-atlas-carry-upright-rear-v1 (frozen v2 shield mount)",
                "closeOrthoScale": CLOSE_ORTHO, "spriteOrthoScale": 976.0, "samples": opt.samples,
                "turntables": TURNTABLES, "correction": correction_info,
                "correctionBoneSpace": [list(r) for r in correction] if correction else None,
                "rows": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=list) + "\n",
                                       encoding="utf-8")
    print("HOBILAR_SHIELD_MANIFEST=" + str(out / "manifest.json"), flush=True)


if __name__ == "__main__":
    main()
