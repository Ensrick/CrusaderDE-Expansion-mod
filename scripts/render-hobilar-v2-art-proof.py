"""Bounded, versioned Hobilar v2 art proof; never an atlas or game install.

Samples exact Knight target phases under the corrected fixed-light turntable.
The native SH2 rig/animations remain intact. This candidate moves the cloth
attachment up the spear, scales it at its root, selects only a UV cross for
team color, tapers boot vertices and applies a small topology-aware smoothing
step. All results are confined to a fresh output directory.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_v2_target_helpers", ROOT / "scripts/render-hobilar-knight-target.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
base, proof, sample, motion = target.base, target.proof, target.sample, target.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


DEFAULT_PLAN = ROOT / "output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json"
DEFAULT_FLAG_ART = ROOT / "output/sh2-hobilar/v2-pennant-cross-uvmask-20260923-v3/manifest.json"
DEFAULT_SHIELD_ART = ROOT / "output/sh2-hobilar/shield-team-candidate-20260922/manifest.json"
DEFAULT_RIDER_ART = ROOT / "output/sh2-hobilar/team-source-gemini-x08t5n-v1"
SAMPLES = (
    ("idle-quarter", "lc_idle_1", 7, Fraction(0)),
    ("idle-flank", "lc_idle_1", 6, Fraction(0)),
    ("attack-flank", "lc_stationary_attack", 6, Fraction(8, 17)),
    ("death-fall", "lc_death", 6, Fraction(12, 23)),
    ("death-settled", "lc_death", 6, Fraction(1)),
)
CONTINUITY_SAMPLES = (
    *((f"attack-p{phase:02d}", "lc_stationary_attack", 6, Fraction(phase, 17))
      for phase in (0, 3, 6, 8, 11, 14, 17)),
    *((f"death-p{phase:02d}", "lc_death", 6, Fraction(phase, 23))
      for phase in (0, 4, 8, 12, 16, 20, 23)),
)
FLAG_ANCHOR_XY = (7.6, 0.6)


def options() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--flag-art", type=Path, default=DEFAULT_FLAG_ART)
    parser.add_argument("--flag-scale", type=float, default=0.65)
    parser.add_argument("--flag-anchor-z", type=float, default=235.0)
    parser.add_argument("--flag-gravity-blend", type=float, default=0.65)
    parser.add_argument("--death-flag-gravity-blend", type=float, default=0.25)
    parser.add_argument("--lance-min-tip-z", type=float, default=45.0)
    parser.add_argument("--death-min-tip-z", type=float, default=60.0)
    parser.add_argument("--attack-min-tip-z", type=float, default=135.0)
    parser.add_argument("--boot-scale", type=float, default=0.85)
    parser.add_argument("--smooth-factor", type=float, default=0.08)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--selection", default="all",
                        help="all, continuity, or comma-separated named proof/continuity labels")
    return parser.parse_args(argv)


def smooth_mesh(obj: bpy.types.Object, factor: float) -> dict:
    """One clamped, topology-aware Laplacian step; preserve faces/UV/weights."""
    if obj.type != "MESH":
        raise TypeError(obj.name)
    mesh = obj.data
    before = [vertex.co.copy() for vertex in mesh.vertices]
    if factor == 0:
        return {"mesh": obj.name, "vertexCount": len(before), "movedCount": 0,
                "maxDisplacement": 0.0, "meanDisplacement": 0.0}
    neighbors: list[set[int]] = [set() for _ in before]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    displacement = []
    for index, vertex in enumerate(mesh.vertices):
        if not neighbors[index]:
            continue
        mean = sum((before[neighbor] for neighbor in neighbors[index]), Vector()) / len(neighbors[index])
        step = (mean - before[index]) * factor
        if step.length > 1.5:
            step.normalize()
            step *= 1.5
        vertex.co = before[index] + step
        displacement.append(step.length)
    mesh.update()
    return {"mesh": obj.name, "vertexCount": len(before),
            "movedCount": sum(value > 1e-6 for value in displacement),
            "maxDisplacement": round(max(displacement, default=0), 5),
            "meanDisplacement": round(sum(displacement) / max(len(displacement), 1), 5)}


def taper_boots(rider_mesh: bpy.types.Object, boot_scale: float) -> dict:
    """Taper just foot/toe-weighted geometry toward the ankle without seams."""
    names = {index: group.name for index, group in enumerate(rider_mesh.vertex_groups)}
    counts = {"L": 0, "R": 0}
    max_step = 0.0
    for vertex in rider_mesh.data.vertices:
        side_weights = {"L": 0.0, "R": 0.0}
        for assignment in vertex.groups:
            name = names[assignment.group]
            for side in ("L", "R"):
                if name.startswith(f"Bip01 {side} ") and (" Foot" in name or " Toe" in name):
                    side_weights[side] += assignment.weight
        side = max(side_weights, key=side_weights.get)
        influence = min(1.0, side_weights[side])
        if influence < 0.25:
            continue
        old = vertex.co.copy()
        # Local boot/foot z is -1..10. The calf begins above z≈13. Keeping
        # scale at 1 at z=12 avoids a hard ankle join.
        falloff = min(1.0, max(0.0, (12.0 - old.z) / 12.0))
        if falloff == 0:
            continue
        factor = 1.0 - (1.0 - boot_scale) * influence * falloff
        anchor = Vector((17.6 if side == "L" else -17.6, -2.0, 12.0))
        vertex.co = anchor + (old - anchor) * factor
        counts[side] += 1
        max_step = max(max_step, (vertex.co - old).length)
    rider_mesh.data.update()
    if boot_scale < 1 and (counts != {"L": 30, "R": 30} or max_step > 5.0):
        raise RuntimeError(f"Boot taper escaped measured donor groups: {counts}, {max_step}")
    return {"scaleAtFoot": boot_scale, "seamScaleAtZ12": 1.0,
            "modifiedVerticesBySide": counts, "maxDisplacement": round(max_step, 5),
            "topologyAndSkinWeightsUnchanged": True}


def select_flag_cross(flag: list[bpy.types.Object], mask_path: Path) -> None:
    image = bpy.data.images.load(str(mask_path), check_existing=True)
    image.alpha_mode = "CHANNEL_PACKED"
    image.colorspace_settings.name = "Non-Color"
    material = proof.preview.emission_mask_material("HobilarV2FlagCrossOnly", image)
    for obj in flag:
        if obj.type != "MESH":
            continue
        if len(obj.data.polygons) != 18 or obj.data.uv_layers.active is None:
            raise RuntimeError("Changed donor pennant topology/UV")
        obj.data.materials.clear()
        obj.data.materials.append(material)
        for polygon in obj.data.polygons:
            polygon.material_index = 0


def set_white_flag(flag: list[bpy.types.Object]) -> None:
    white = bpy.data.materials.new("HobilarV2WhitePennant")
    white.use_nodes = True
    bsdf = white.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.92, 0.91, 0.88, 1)
    bsdf.inputs["Roughness"].default_value = 0.82
    for obj in flag:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(white)
            for polygon in obj.data.polygons:
                polygon.material_index = 0


def hang_flag(registration: FlagRegistration, flag: list[bpy.types.Object], blend: float) -> dict:
    """Bias cloth toward gravity while preserving the donor's bent/fluttering pose."""
    root, tip = registration._flag_root_tip()
    old_axis = (tip - root).normalized()
    lance_tip = (registration.lance_mesh.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    trailing = -lance_tip
    desired = (trailing * (1 - blend) + Vector((0, 0, -1)) * blend).normalized()
    rotation = old_axis.rotation_difference(desired)
    delta = Matrix.Translation(root) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-root)
    for obj in flag:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    placed_root, placed_tip = registration._flag_root_tip()
    error = (placed_root - root).length
    if error > 0.05:
        raise RuntimeError(f"Gravity-biased pennant detached: {error}")
    return {"rootError": round(error, 5), "axisBefore": list(old_axis),
            "axisAfter": list((placed_tip - placed_root).normalized()),
            "targetAxis": list(desired), "rotationDegrees": math.degrees(rotation.angle),
            "lanceTipAxis": list(lance_tip)}


def lift_lance_about_grip(lance: list[bpy.types.Object], min_tip_z: float) -> dict:
    """Keep spearhead above terrain by pitching the rigid prop at its grip.

    SH2's attack/death donor sometimes drives the long spear through the
    terrain. A bounded rigid correction about local Z=0 preserves its hand
    contact and full shaft length; the animated rider/horse remain untouched.
    """
    mesh = next(obj for obj in lance if obj.type == "MESH")
    grip = mesh.matrix_world @ Vector((0, 0, 0))
    tip = mesh.matrix_world @ Vector((0, 0, 286.79254))
    axis = tip - grip
    result = {"gripBefore": list(grip), "tipBefore": list(tip),
              "minimumTipZ": min_tip_z, "rotationDegrees": 0.0}
    if tip.z < min_tip_z:
        horizontal = Vector((axis.x, axis.y, 0))
        if horizontal.length < 1e-5:
            raise RuntimeError("Cannot pitch a vertical spear about its grip")
        horizontal.normalize()
        vertical = min(min_tip_z - grip.z, axis.length * 0.95)
        horizontal_length = math.sqrt(axis.length * axis.length - vertical * vertical)
        desired = horizontal * horizontal_length + Vector((0, 0, vertical))
        rotation = axis.rotation_difference(desired)
        change = Matrix.Translation(grip) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-grip)
        for obj in lance:
            if obj.type == "MESH":
                obj.matrix_world = change @ obj.matrix_world
        bpy.context.view_layer.update()
        result["rotationDegrees"] = round(math.degrees(rotation.angle), 4)
    after = mesh.matrix_world @ Vector((0, 0, 286.79254))
    final_grip = mesh.matrix_world @ Vector((0, 0, 0))
    result["tipAfter"] = list(after)
    result["gripError"] = round((grip - final_grip).length, 5)
    if result["gripError"] > 0.05:
        raise RuntimeError("Rigid spear correction left the rider's hand")
    if after.z < min_tip_z - 0.05:
        raise RuntimeError(f"Spear tip still below terrain threshold: {result}")
    return result


def records_for(plan: dict, selection: str) -> list[tuple[str, dict]]:
    if selection == "continuity":
        catalog = CONTINUITY_SAMPLES
        requested = None
    elif selection == "all":
        catalog = SAMPLES
        requested = None
    else:
        catalog = SAMPLES + CONTINUITY_SAMPLES
        requested = {name.strip() for name in selection.split(",")}
    names = {item[0] for item in catalog}
    if requested is not None and (not requested or not requested <= names):
        raise ValueError(f"Selection must be one of {sorted(names)}")
    rows = []
    for label, clip, direction, fraction in catalog:
        if requested is not None and label not in requested:
            continue
        matches = [item for item in plan["records"]
                   if item["donorClip"] == clip and item["donorDirection"] == direction
                   and target.exact_fraction(item) == fraction and "x" not in item["sprite"]]
        if not matches:
            raise RuntimeError(f"No exact target phase for {label}")
        rows.append((label, matches[0]))
    return rows


def main() -> None:
    opt = options()
    if not (0.4 <= opt.flag_scale <= 1.0 and 200 <= opt.flag_anchor_z <= 250 and
            0 <= opt.flag_gravity_blend <= 0.85 and
            0 <= opt.death_flag_gravity_blend <= 0.85 and
            0 <= opt.lance_min_tip_z <= 80 and 45 <= opt.death_min_tip_z <= 80 and
            80 <= opt.attack_min_tip_z <= 180 and
            0.7 <= opt.boot_scale <= 1.0 and
            0 <= opt.smooth_factor <= 0.15 and 8 <= opt.samples <= 64):
        raise ValueError("Art proof parameters exceed the bounded v2 trial")
    if base.game_running():
        raise RuntimeError("SHCDE is running; defer hidden Blender v2 proof")
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    plan_path, flag_art_path = opt.plan.resolve(), opt.flag_art.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    flag_art = json.loads(flag_art_path.read_text(encoding="utf-8"))
    shield_art = json.loads(DEFAULT_SHIELD_ART.read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080:
        raise ValueError("Expected corrected exact Knight target plan")
    native_map = [next(record["donorDirection"] for record in plan["records"]
                       if record["sprite"] == f"body_knight-{facing}")
                  for facing in range(8)]
    if native_map != [5, 6, 7, 0, 1, 2, 3, 4]:
        raise ValueError("V2 proof requires corrected camera-orbit facing map")
    if flag_art["schema"] != "hobilar-v2-pennant-cross-uvmask-v1":
        raise ValueError("Expected cross-only v2 pennant art")
    cross_mask = Path(flag_art["mask"]["path"])
    if target.sha256(cross_mask) != flag_art["mask"]["sha256"]:
        raise ValueError("Pennant UV cross mask changed")
    selected = records_for(plan, opt.selection)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    out.mkdir(parents=True)
    for sub in ("raw/color", "raw/mask", "raw/shadow"):
        (out / sub).mkdir(parents=True)
    rows = []
    for clip in dict.fromkeys(record["donorClip"] for _, record in selected):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        camera = sample.setup_camera(target.camera_settings(plan))
        proof.configure_cycles(opt.samples)
        proof.scene_lighting()
        lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
        bpy.context.view_layer.update()
        bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
        files, geometry = plan["donorFiles"][clip], plan["geometry"]
        rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
        horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
        flag = motion.import_gr2(Path(files["flag"]["path"]))
        lance = motion.import_gr2(Path(geometry["lance"]["path"]))
        shield = motion.import_gr2(Path(geometry["shield"]["path"]))
        groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
        rig = motion.rig_of(rider, "rider")
        batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
        action = next(item for item in batch["actions"] if item["name"] == clip)
        freeze_horse = "freeze" in action["horseTiming"]
        timelines = {
            "rider": sample.assign_action(rig, repeats=2 if clip == "lc_idle_1" else 1),
            "horse": sample.assign_action(motion.rig_of(horse, "horse"), freeze=freeze_horse),
            "flag": sample.assign_action(motion.rig_of(flag, "flag")),
        }
        rider_mesh = next(obj for obj in rider if obj.type == "MESH")
        boot_audit = taper_boots(rider_mesh, opt.boot_scale)
        smoothing = [smooth_mesh(obj, opt.smooth_factor)
                     for group in (rider, horse) for obj in group if obj.type == "MESH"]
        bpy.context.scene.frame_set(1)
        hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount_lance_forward(rig, lance)
        lance_bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
        flag_anchor = Vector((FLAG_ANCHOR_XY[0], FLAG_ANCHOR_XY[1], opt.flag_anchor_z))
        registration = FlagRegistration(flag, lance, anchor_local=flag_anchor)
        texture = DEFAULT_RIDER_ART / "hobilar-neutral-diffuse.png"
        uv_mask = DEFAULT_RIDER_ART / "hobilar-front-cross-uvmask.png"
        proof.set_neutral_materials(groups, texture, uv_mask)
        shield_job = {"settings": {"shieldMaterialPolicy": "face-neutral-uvmask-v1"},
                      "sourceHashes": {
                          "shieldNeutralDiffuse": {"path": shield_art["files"]["neutralDiffuse"]["path"]},
                          "shieldFaceUvMask": {"path": shield_art["files"]["faceUvMask"]["path"]},
                      }}
        target.apply_shield_material_policy(groups, shield_job, "beauty")
        set_white_flag(flag)
        beauty = base.snapshot_materials(groups)
        proof.set_mask_materials(groups, uv_mask)
        target.apply_shield_material_policy(groups, shield_job, "mask")
        select_flag_cross(flag, cross_mask)
        mask = base.snapshot_materials(groups)
        scene = bpy.context.scene
        for label, record in ((label, record) for label, record in selected if record["donorClip"] == clip):
            fraction = target.exact_fraction(record)
            target.assert_source_frames(record, timelines, fraction, freeze_horse)
            for obj in lance:
                if obj.type == "MESH":
                    obj.matrix_basis = lance_bases[obj.name].copy()
            orbit = Matrix.Rotation(math.radians(record["turntableDegrees"]), 4, "Z")
            for obj in [camera] + lights:
                obj.matrix_world = orbit @ bases[obj.name]
            bpy.context.view_layer.update()
            timeline = Fraction(1, 1) + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            scene.frame_set(whole, subframe=float(timeline - whole))
            minimum_tip_z = (opt.attack_min_tip_z if clip == "lc_stationary_attack"
                             else opt.death_min_tip_z if clip == "lc_death"
                             else opt.lance_min_tip_z)
            lance_adjustment = lift_lance_about_grip(lance, minimum_tip_z)
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Pennant detached: {label}: {pennant}")
            gravity_blend = (opt.death_flag_gravity_blend if clip == "lc_death"
                             else opt.flag_gravity_blend)
            hang = hang_flag(registration, flag, gravity_blend)
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale = Matrix.Translation(root) @ Matrix.Scale(opt.flag_scale, 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = scale @ obj.matrix_world
            bpy.context.view_layer.update()
            placed_root, _ = registration._flag_root_tip()
            if (placed_root - root).length > 0.05:
                raise RuntimeError(f"Pennant scale detached root: {label}")
            pivot = world_to_camera_view(scene, camera, Vector(record["groundAnchorWorld"]))
            expected = record["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Ground anchor moved: {label}")
            shield_points = motion.mesh_vertices(shield)
            shield_center = sum(shield_points, Vector()) / len(shield_points)
            shield_local_x = (rig.matrix_world.inverted() @ shield_center).x
            if shield_local_x <= 0:
                raise RuntimeError(f"Shield left arm: {label}")
            names = [obj for group in groups.values() for obj in group]
            points = [world_to_camera_view(scene, camera, vertex) for vertex in motion.mesh_vertices(names)]
            flag_points = [world_to_camera_view(scene, camera, vertex)
                           for vertex in motion.mesh_vertices(flag)]
            flag_world_min_z = min(vertex.z for vertex in motion.mesh_vertices(flag))
            limits = [[min(point.x for point in points), min(point.y for point in points)],
                      [max(point.x for point in points), max(point.y for point in points)]]
            flag_limits = [[min(point.x for point in flag_points), min(point.y for point in flag_points)],
                           [max(point.x for point in flag_points), max(point.y for point in flag_points)]]
            if any(value <= 0 or value >= 1 for pair in limits for value in pair):
                raise RuntimeError(f"Clipped v2 geometry: {label}: {limits}")
            shadow = base.projected_shadow_triangles(groups, camera, 512, record["donorDirection"])
            (out / "raw/shadow" / f"{label}.json").write_text(json.dumps({
                "groups": ["rider", "horse", "shield"], "triangles": shadow,
                "shadowSlopeWorld": list(orbit @ base.SHADOW_SLOPE)}, indent=2) + "\n", encoding="utf-8")
            base.restore_materials(groups, beauty)
            scene.view_settings.view_transform = "Standard"
            scene.view_settings.look = "Medium High Contrast"
            color_path = out / "raw/color" / f"{label}.png"
            base.render_png(color_path)
            base.restore_materials(groups, mask)
            scene.view_settings.view_transform = "Raw"
            scene.view_settings.look = "None"
            mask_path = out / "raw/mask" / f"{label}_m.png"
            base.render_png(mask_path)
            row = {"label": label, "representativeSprite": record["sprite"],
                   "renderKey": record["renderKey"], "donorClip": clip,
                   "donorDirection": record["donorDirection"],
                   "targetPhaseFraction": record["targetPhaseFraction"],
                   "sourceFrames": record["sourceFrames"], "timelineFrame": float(timeline),
                   "color": str(color_path.relative_to(out)), "colorSha256": target.sha256(color_path),
                   "mask": str(mask_path.relative_to(out)), "maskSha256": target.sha256(mask_path),
                   "pivotBottomOrigin": [pivot.x, pivot.y], "projectedBounds": limits,
                   "flagProjectedBounds": flag_limits,
                   "flagWorldMinZ": round(flag_world_min_z, 5),
                   "shieldRigLocalX": shield_local_x, "pennant": pennant,
                   "flagHang": hang, "flagGravityBlend": gravity_blend,
                   "lanceAdjustment": lance_adjustment,
                   "scaledRootError": round((placed_root - root).length, 5),
                   "bootTaper": boot_audit, "smoothing": smoothing}
            rows.append(row)
            print(f"HOBILAR_V2_PROOF={label}", flush=True)
    manifest = {"schema": "hobilar-v2-art-proof-v1",
                "status": "bounded art QA only; no full atlas, packing, install, or game launch",
                "plan": str(plan_path), "planSha256": target.sha256(plan_path),
                "flagArt": str(flag_art_path), "flagArtSha256": target.sha256(flag_art_path),
                "riderArt": str(DEFAULT_RIDER_ART), "shieldArt": str(DEFAULT_SHIELD_ART),
                "settings": {"flagAnchorLanceLocal": [*FLAG_ANCHOR_XY, opt.flag_anchor_z],
                             "flagScale": opt.flag_scale, "flagGravityBlend": opt.flag_gravity_blend,
                             "deathFlagGravityBlend": opt.death_flag_gravity_blend,
                             "lanceMinimumTipZ": opt.lance_min_tip_z,
                             "deathMinimumTipZ": opt.death_min_tip_z,
                             "attackMinimumTipZ": opt.attack_min_tip_z,
                             "bootScale": opt.boot_scale,
                             "smoothFactor": opt.smooth_factor, "cyclesSamples": opt.samples,
                             "cameraElevationDegrees": 30},
                "rows": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_V2_MANIFEST=" + str(out / "manifest.json"), flush=True)


if __name__ == "__main__":
    main()
