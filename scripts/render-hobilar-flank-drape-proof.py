"""Preview short, horse-skinned Hobilar flank cloth; never write an atlas.

Uses the frozen SH2 v2 source job and its donor horse/rider/weapon/flag meshes.
Both cloth panels inherit weights from the same animated horse mesh, without
editing the horse mesh, armature, or action. Rendered team tints are diagnostic;
the raw mask is the intended DE team-selection evidence.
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
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_flank_target_helpers", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
proof, sample, motion, base, art = target.proof, target.sample, target.motion, target.base, target.art
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


# The cloth covers only the saddle-adjacent body: no head, neck, chest, or rump
# cap as on a heavily barded knight. Horse-local source coordinates are verified
# against the actual GR2 mesh below; they are not assumed to be global axes.
Y_COLUMNS = (-37.0, -29.0, -20.0, -8.0, 0.0, 8.0, 20.0, 29.0, 37.0)
Z_ROWS = (0.0, .13, .35, .48, .61, .84, 1.0)
SAMPLES = (("idle", "lc_idle_1", Fraction(1, 3), 330.0),
           ("walk", "lc_walk", Fraction(1, 2), 330.0),
           ("canter", "lc_canter", Fraction(1, 2), 60.0))


def options() -> argparse.Namespace:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--elevation", type=float, default=25.0)
    return parser.parse_args(args)


def principled(name: str, rgb: tuple[float, float, float]):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = .88
    return mat


def flat_mask(name: str, value: float):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (value, 0, 0, 1)
    emission.inputs["Strength"].default_value = 1
    mat.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return mat


def horse_source(horse: list[bpy.types.Object]):
    meshes = [obj for obj in horse if obj.type == "MESH"]
    if len(meshes) != 1 or len(meshes[0].data.vertices) != 493:
        raise RuntimeError("Expected the frozen 493-vertex SH2 light-cavalry horse")
    mesh = meshes[0]
    arms = [mod for mod in mesh.modifiers if mod.type == "ARMATURE" and mod.object]
    if len(arms) != 1 or len(mesh.vertex_groups) == 0:
        raise RuntimeError("Horse must have its one original armature and vertex groups")
    return mesh, arms[0].object


def body_vertices(mesh: bpy.types.Object, side: int):
    points = [vert for vert in mesh.data.vertices
              if 150 <= vert.co.z <= 225 and abs(vert.co.y) <= 65 and
              vert.co.x * side >= 8]
    # The actual frozen donor has only 13-14 vertices per flank in this
    # torso window (its total mesh is just 493 vertices). Duplicated UV-seam
    # vertices are intentional and still carry the source skin weights.
    if len(points) < 10:
        span = {axis: [min(getattr(v.co, axis) for v in mesh.data.vertices),
                       max(getattr(v.co, axis) for v in mesh.data.vertices)]
                for axis in "xyz"}
        raise RuntimeError(f"Could not locate donor horse torso on side {side}: {len(points)} {span}")
    return points


def flank_x(points, y: float, z: float) -> float:
    nearest = sorted(points, key=lambda v: (v.co.y - y) ** 2 +
                     (v.co.z - z) ** 2)[:10]
    # The outside quartile of nearby body vertices avoids choosing an inner
    # folded vertex while avoiding a single isolated saddle/leg outlier.
    widths = sorted(abs(v.co.x) for v in nearest)
    width = (widths[6] + widths[7]) / 2
    if not 12 <= width <= 42:
        raise RuntimeError(f"Unexpected donor horse flank width {width:.3f} at Y={y}, Z={z}")
    return width


def copy_horse_skin(drape: bpy.types.Object, source: bpy.types.Object,
                    armature: bpy.types.Object, side_points) -> dict:
    source_names = {group.index: group.name for group in source.vertex_groups}
    target_groups = {name: drape.vertex_groups.new(name=name)
                     for name in source_names.values()}
    transferred = 0
    for index, vertex in enumerate(drape.data.vertices):
        nearest = sorted(side_points,
                         key=lambda donor: (donor.co - vertex.co).length_squared)[:4]
        weights: dict[str, float] = {}
        total = 0.0
        for donor in nearest:
            influence = 1 / max((donor.co - vertex.co).length_squared, 1)
            total += influence
            for assignment in donor.groups:
                name = source_names[assignment.group]
                weights[name] = weights.get(name, 0.0) + influence * assignment.weight
        final = sum(weights.values())
        if not weights or final <= 0 or total <= 0:
            raise RuntimeError(f"No donor horse weights near drape vertex {index}")
        for name, value in weights.items():
            if value / final >= .001:
                target_groups[name].add([index], value / final, "REPLACE")
        transferred += 1
    modifier = drape.modifiers.new("Inherit original horse gait", "ARMATURE")
    modifier.object = armature
    bpy.context.view_layer.update()
    return {"verticesSkinned": transferred, "sourceHorseVertices": len(source.data.vertices),
            "horseArmature": armature.name, "weightPolicy": "nearest-four-same-side-donor-vertices"}


def build_panel(side: int, horse_mesh: bpy.types.Object,
                horse_rig: bpy.types.Object, white, cross) -> tuple:
    body = body_vertices(horse_mesh, side)
    coords = []
    widths = []
    for y in Y_COLUMNS:
        falloff = (abs(y) / Y_COLUMNS[-1]) ** 1.5
        top = 197.0 - 2.0 * falloff
        hem = 163.0 + 5.0 * falloff
        surface = flank_x(body, y, top - 4)
        widths.append(round(surface, 3))
        for t in Z_ROWS:
            z = top + (hem - top) * t
            ripple = .9 * math.sin((y + 37) * math.pi / 18) * t
            x = side * (surface + 2.0 + 2.1 * t + ripple)
            coords.append((x, y, z))
    faces = []
    cross_flags = []
    rows = len(Z_ROWS)
    for column in range(len(Y_COLUMNS) - 1):
        ymid = (Y_COLUMNS[column] + Y_COLUMNS[column + 1]) / 2
        for row in range(rows - 1):
            tmid = (Z_ROWS[row] + Z_ROWS[row + 1]) / 2
            marked = abs(ymid) < 8 or (abs(ymid) < 29 and .35 <= tmid <= .61)
            a = column * rows + row
            b = (column + 1) * rows + row
            c = b + 1
            d = a + 1
            face = (a, b, c, d) if side < 0 else (d, c, b, a)
            faces.append(face)
            cross_flags.append(marked)
    mesh = bpy.data.meshes.new(f"HobilarLightFlankCloth_{'left' if side > 0 else 'right'}")
    mesh.from_pydata(coords, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = horse_mesh.matrix_world.copy()
    skin = copy_horse_skin(obj, horse_mesh, horse_rig, body)
    obj.data.materials.append(white)
    obj.data.materials.append(cross)
    for poly, marked in zip(obj.data.polygons, cross_flags):
        poly.material_index = int(marked)
        poly.use_smooth = True
    if sum(cross_flags) < 10:
        raise RuntimeError("Horse-side cross disappeared from the mesh")
    return obj, {"side": "left" if side > 0 else "right",
                 "sourceBodyVertices": len(body), "bodySurfaceWidths": widths,
                 "topZCenter": 197.0, "hemZCenter": 163.0,
                 "crossFaces": sum(cross_flags), "faces": len(faces), **skin}


def sample_frame(scene, fraction: Fraction) -> float:
    timeline = Fraction(1) + 100 * fraction
    whole = timeline.numerator // timeline.denominator
    scene.frame_set(whole, subframe=float(timeline - whole))
    return float(timeline)


def main() -> None:
    opt = options()
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing Hobilar flank preview")
    if not 8 <= opt.samples <= 64 or not 15 <= opt.elevation <= 35:
        raise ValueError("Preview samples must be 8..64, elevation 15..35 degrees")
    out = opt.out.resolve()
    if not out.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) or \
       not out.name.startswith("flank-drape-proof-") or out.exists():
        raise ValueError("Use a fresh output/sh2-hobilar/flank-drape-proof-* directory")
    candidate = opt.candidate.resolve()
    if not candidate.is_relative_to((ROOT / "output/sh2-hobilar/candidates").resolve()):
        raise ValueError("Source must be a frozen Hobilar candidate")
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("artVariant") != "hobilar-v2-white-cross-tip-banner" or job.get("mode") != "full":
        raise ValueError("Expected the frozen full SH2 v2 source job")
    for name, digest in job["codeHashes"].items():
        if target.sha256(ROOT / name) != digest:
            raise ValueError(f"Frozen world pipeline changed: {name}")
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])) != entry["sha256"]:
            raise ValueError(f"Donor source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore  # noqa: E402
    io_scene_gr2.register()
    out.mkdir(parents=True)
    report = {"schema": "hobilar-flank-drape-preview-v1", "status": "preview-only",
              "worldAtlasChanged": False, "installedAssetsChanged": False,
              "sourceJob": str(job_path), "sourceJobSha256": target.sha256(job_path),
              "samples": opt.samples, "elevationDegrees": opt.elevation, "renders": []}

    for label, clip, fraction, yaw in SAMPLES:
        if base.game_running():
            raise RuntimeError("SHCDE started; stopping the preview between samples")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        camera_recipe = target.camera_settings(plan)
        camera = sample.setup_camera(camera_recipe)
        camera_target = Vector(camera_recipe["settings"]["cameraTargetWorld"])
        distance = 750.0
        camera.location = camera_target + Vector((0, -distance,
                                                  distance * math.tan(math.radians(opt.elevation))))
        camera.rotation_euler = (camera_target - camera.location).to_track_quat("-Z", "Y").to_euler()
        proof.configure_cycles(opt.samples)
        proof.scene_lighting()
        lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
        orbit = Matrix.Rotation(math.radians(yaw), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ obj.matrix_world
        files, geometry = plan["donorFiles"][clip], plan["geometry"]
        rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
        horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
        flag = motion.import_gr2(Path(files["flag"]["path"]))
        lance = motion.import_gr2(Path(geometry["lance"]["path"]))
        shield = motion.import_gr2(Path(geometry["shield"]["path"]))
        groups = {"rider": rider, "horse": horse, "flag": flag,
                  "lance": lance, "shield": shield}
        action = next(row for row in batch["actions"] if row["name"] == clip)
        rider_rig = motion.rig_of(rider, "rider")
        horse_mesh, horse_rig = horse_source(horse)
        timelines = {
            "rider": sample.assign_action(rider_rig, repeats=2 if clip == "lc_idle_1" else 1),
            "horse": sample.assign_action(horse_rig, freeze="freeze" in action["horseTiming"]),
            "flag": sample.assign_action(motion.rig_of(flag, "flag")),
        }
        white = principled("DrapeIvory", (.87, .86, .81))
        neutral_cross = principled("DrapeNeutralCross", (.73, .71, .67))
        red_cross = principled("DrapeRedTeamExample", (.78, .10, .18))
        blue_cross = principled("DrapeBlueTeamExample", (.05, .50, .73))
        black_mask = flat_mask("DrapeMaskBlack", 0.0)
        red_mask = flat_mask("DrapeMaskCrossOnly", 1.0)
        drapes = []
        audits = []
        for side in (-1, 1):
            obj, audit = build_panel(side, horse_mesh, horse_rig, white, neutral_cross)
            drapes.append(obj)
            audits.append(audit)
        groups["drape"] = drapes
        rider_mesh = next(obj for obj in rider if obj.type == "MESH")
        art.taper_boots(rider_mesh, job["settings"]["bootScale"])
        for mesh in [rider_mesh, horse_mesh]:
            art.smooth_mesh(mesh, job["settings"]["smoothFactor"])
        sample_frame(bpy.context.scene, Fraction(0))
        rest_pose = [motion.mesh_vertices([obj]) for obj in drapes]
        sample_frame(bpy.context.scene, fraction)
        animated_pose = [motion.mesh_vertices([obj]) for obj in drapes]
        animated_distance = [round(max((a - b).length for a, b in zip(after, before)), 4)
                             for before, after in zip(rest_pose, animated_pose)]
        hobilar_mount.mount(rider_rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount_lance_forward(rider_rig, lance)
        registration = FlagRegistration(flag, lance,
                                        anchor_local=Vector(job["settings"]["flagAnchorLanceLocal"]))
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > .05:
            raise RuntimeError(f"Donor flag detached in {label}: {pennant}")
        art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"])
        root = registration.lance_mesh.matrix_world @ registration.anchor_local
        scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ Matrix.Translation(-root)
        for obj in flag:
            obj.matrix_world = scale @ obj.matrix_world
        texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
        uv_mask = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
        proof.set_neutral_materials(groups, texture, uv_mask)
        target.apply_shield_material_policy(groups, job, "beauty")
        art.set_white_flag(flag)
        beauty = base.snapshot_materials(groups)
        proof.set_mask_materials(groups, uv_mask)
        target.apply_shield_material_policy(groups, job, "mask")
        art.select_flag_cross(flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
        for obj in drapes:
            obj.data.materials[0] = black_mask
            obj.data.materials[1] = red_mask
        mask = base.snapshot_materials(groups)
        scene = bpy.context.scene
        scene.render.resolution_x = plan["camera"]["canvasPixels"]
        scene.render.resolution_y = plan["camera"]["canvasPixels"]
        scene.render.resolution_percentage = 100
        outputs = {}
        for pass_name, cross_material in (("neutral", neutral_cross),
                                          ("red-example", red_cross),
                                          ("blue-example", blue_cross)):
            base.restore_materials(groups, beauty)
            for obj in drapes:
                obj.data.materials[1] = cross_material
            scene.view_settings.view_transform = "Standard"
            scene.view_settings.look = job["settings"]["look"]
            path = out / f"{label}-{pass_name}.png"
            base.render_png(path)
            outputs[pass_name] = {"path": path.name, "sha256": target.sha256(path)}
        base.restore_materials(groups, mask)
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        mask_path = out / f"{label}-team-mask.png"
        base.render_png(mask_path)
        outputs["teamMask"] = {"path": mask_path.name, "sha256": target.sha256(mask_path)}
        report["renders"].append({"label": label, "clip": clip,
                                  "donorFraction": [fraction.numerator, fraction.denominator],
                                  "yawDegrees": yaw, "timelineFrame": float(1 + 100 * fraction),
                                  "sourceActions": timelines, "panels": audits,
                                  "maxSkinnedVertexTravelFromPhaseZero": animated_distance,
                                  "flagRootError": pennant["rootError"], "outputs": outputs})
        print("HOBILAR_FLANK_PROOF=" + label, flush=True)
    manifest = out / "manifest.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_FLANK_PROOF_MANIFEST=" + str(manifest), flush=True)


if __name__ == "__main__":
    main()
