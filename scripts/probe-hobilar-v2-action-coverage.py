"""Geometry-only v2 pennant/prop scan across all 13 SH2 action pairings.

No pixels, game, atlas, or native assets are written. This is a preflight for
the long exact-target bake, sampling five timeline landmarks per action.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("hobilar_v2_coverage_helpers",
                                              ROOT / "scripts/render-hobilar-v2-art-proof.py")
art = importlib.util.module_from_spec(spec)
spec.loader.exec_module(art)
target, motion, sample = art.target, art.motion, art.sample
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=art.DEFAULT_PLAN)
    parser.add_argument("--motion-gravity-blend", type=float, default=0.65)
    parser.add_argument("--motion-min-tip-z", type=float, default=45.0)
    parser.add_argument("--death-min-tip-z", type=float, default=45.0)
    parser.add_argument("--full-target", action="store_true",
                        help="Evaluate every distinct exact target phase and account for 944 render keys")
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    if art.base.game_running():
        raise RuntimeError("SHCDE is running; defer v2 geometry scan")
    plan_path = opt.plan.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["schema"] != "hobilar-knight-target-plan-v1" or len(plan["donorFiles"]) != 13:
        raise ValueError("Expected exact 13-action target plan")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    target_keys = {record["renderKey"]: record for record in plan["records"]}
    phases_by_clip: dict[str, dict[Fraction, list[str]]] = {}
    if opt.full_target:
        if len(target_keys) != 944:
            raise ValueError("Expected 944 unique exact Knight target keys")
        for key, record in target_keys.items():
            fraction = target.exact_fraction(record)
            phases_by_clip.setdefault(record["donorClip"], {}).setdefault(fraction, []).append(key)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    rows = []
    for clip, files in plan["donorFiles"].items():
        if opt.full_target and clip not in phases_by_clip:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        geometry = plan["geometry"]
        rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
        horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
        flag = motion.import_gr2(Path(files["flag"]["path"]))
        lance = motion.import_gr2(Path(geometry["lance"]["path"]))
        shield = motion.import_gr2(Path(geometry["shield"]["path"]))
        rig = motion.rig_of(rider, "rider")
        action = next(item for item in batch["actions"] if item["name"] == clip)
        sample.assign_action(rig, repeats=2 if clip == "lc_idle_1" else 1)
        sample.assign_action(motion.rig_of(horse, "horse"), freeze="freeze" in action["horseTiming"])
        sample.assign_action(motion.rig_of(flag, "flag"))
        rider_mesh = next(obj for obj in rider if obj.type == "MESH")
        art.taper_boots(rider_mesh, 0.85)
        for group in (rider, horse):
            for obj in group:
                if obj.type == "MESH":
                    art.smooth_mesh(obj, 0.08)
        bpy.context.scene.frame_set(1)
        hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount_lance_forward(rig, lance)
        bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
        registration = FlagRegistration(flag, lance, anchor_local=Vector((7.6, 0.6, 235.0)))
        phase_keys = (phases_by_clip[clip] if opt.full_target else
                      {fraction: [] for fraction in
                       (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1))})
        for fraction, render_keys in sorted(phase_keys.items()):
            for obj in lance:
                if obj.type == "MESH":
                    obj.matrix_basis = bases[obj.name].copy()
            timeline = Fraction(1) + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            bpy.context.scene.frame_set(whole, subframe=float(timeline - whole))
            adjustment = art.lift_lance_about_grip(
                lance, 135 if clip == "lc_stationary_attack" else
                opt.death_min_tip_z if clip == "lc_death" else opt.motion_min_tip_z)
            aligned = registration.align_current_frame(rotate_trailing=False)
            hang = art.hang_flag(registration, flag, 0.25 if clip == "lc_death"
                                 else opt.motion_gravity_blend)
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale = Matrix.Translation(root) @ Matrix.Scale(0.65, 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = scale @ obj.matrix_world
            bpy.context.view_layer.update()
            scaled_root, _ = registration._flag_root_tip()
            flag_min = min(point.z for point in motion.mesh_vertices(flag))
            rows.append({"clip": clip,
                         "phase": {"numerator": fraction.numerator, "denominator": fraction.denominator},
                         "coveredRenderKeys": render_keys,
                         "flagWorldMinZ": round(flag_min, 4),
                         "flagRootError": round(max(aligned["rootError"], hang["rootError"],
                                                    (scaled_root - root).length), 5),
                         "lanceTipWorldZ": round(adjustment["tipAfter"][2], 4),
                         "lanceCorrectionDegrees": adjustment["rotationDegrees"]})
        print(f"HOBILAR_V2_COVERAGE={clip}", flush=True)
    covered = {key for row in rows for key in row["coveredRenderKeys"]}
    minimum = min(row["flagWorldMinZ"] for row in rows)
    root_error = max(row["flagRootError"] for row in rows)
    passed = (covered == set(target_keys) and minimum >= 0 and root_error <= .05)
    worst = min(rows, key=lambda row: row["flagWorldMinZ"])
    report = {"schema": "hobilar-v2-action-coverage-v1",
              "status": ("PASS exact Knight target geometry" if passed else
                         "FAIL exact Knight target geometry") if opt.full_target else "sampled geometry only",
              "sourcePlan": str(plan_path), "sourcePlanSha256": target.sha256(plan_path),
              "actions": len(phases_by_clip) if opt.full_target else len(plan["donorFiles"]),
              "samplesPerAction": "all exact target fractions" if opt.full_target else 5,
              "distinctPhasesEvaluated": len(rows), "coveredRenderKeys": len(covered),
              "motionGravityBlend": opt.motion_gravity_blend,
              "motionMinimumTipZ": opt.motion_min_tip_z,
              "deathMinimumTipZ": opt.death_min_tip_z,
              "lowestFlagWorldZ": minimum,
              "worstFlagPose": {"clip": worst["clip"], "phase": worst["phase"],
                                "flagWorldMinZ": worst["flagWorldMinZ"]},
              "maximumRootError": root_error,
              "rows": rows}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_V2_COVERAGE_REPORT=" + str(out), flush=True)
    if opt.full_target and not passed:
        raise RuntimeError(f"Exact Knight target geometry preflight failed: {report['worstFlagPose']}")


if __name__ == "__main__":
    main()
