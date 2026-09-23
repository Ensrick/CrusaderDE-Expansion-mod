"""Render a bounded, headless Hobilar batch sample from a complete frame plan.

This Workbench geometry pass checks timing, eight facings, spear/pennant/shield
assembly, projected pivots, and clipping. It is not a beauty/mask/atlas export.
The complete 1,960-frame plan is deliberately not rendered by this script.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("hobilar_motion_helpers", ROOT / "scripts/hobilar-motion-proof.py")
motion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(motion)
import hobilar_mount  # noqa: E402
import hobilar_flag_mount  # noqa: E402


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--only", default="", help="Comma-separated rider action names for a bounded diagnostic")
    p.add_argument("--direction", type=int, default=1, help="Diagnostic facing 0..7 for non-idle actions")
    p.add_argument("--phase-review", action="store_true", help="Render five phases for each --only action at the diagnostic facing")
    p.add_argument("--no-flag-rotation", action="store_true", help="Translate cloth root onto shaft but preserve donor rotation")
    return p.parse_args(argv)


def select_frames(plan: dict, only: set[str], direction: int, phase_review: bool) -> list[dict]:
    by_action: dict[str, list[dict]] = {}
    for frame in plan["frames"]:
        by_action.setdefault(frame["action"], []).append(frame)
    chosen = []
    for action in plan["actions"]:
        name = action["name"]
        if only and name not in only:
            continue
        count = action["samplesPerFacing"]
        frames = by_action[name]
        if phase_review:
            indices = {round((count - 1) * phase) for phase in (0, 0.25, 0.5, 0.75, 1)}
            chosen.extend(f for f in frames if f["direction"] == direction and
                          f["sampleIndex"] in indices)
        elif name == "lc_idle_1":
            chosen.extend(f for f in frames if f["sampleIndex"] == count // 2)
        elif name in {"lc_walk", "lc_canter_attack", "lc_stationary_attack"}:
            chosen.extend(f for f in frames if f["direction"] == direction and
                          f["sampleIndex"] == count // 2)
        elif name == "lc_death":
            chosen.extend(f for f in frames if f["direction"] == direction and
                          f["sampleIndex"] in {0, count // 2, count - 1})
    if not chosen:
        raise ValueError("No frames selected; check --only action names")
    if not only and not phase_review and len(chosen) != 14:
        raise AssertionError(f"Expected 14 sample frames, got {len(chosen)}")
    return chosen


def assign_action(rig: bpy.types.Object, repeats: int = 1, freeze: bool = False) -> dict:
    data = rig.animation_data
    action = data.action if data else None
    if action is None:
        raise RuntimeError(f"No imported action on {rig.name}")
    start, end = tuple(float(v) for v in action.frame_range)
    data.action = None
    track = data.nla_tracks.new()
    track.name = "Hobilar sample timeline"
    strip = track.strips.new(action.name, 1, action)
    if freeze:
        strip.action_frame_start = min(start + 11, end - 1)
        strip.action_frame_end = strip.action_frame_start + 1
    else:
        strip.action_frame_start = start
        strip.action_frame_end = end
        strip.repeat = repeats
    strip.scale = 100.0 / ((strip.action_frame_end - strip.action_frame_start) * strip.repeat)
    strip.extrapolation = "HOLD"
    return {"name": action.name, "range": [start, end], "repeat": repeats,
            "frozen": freeze, "proofStripScale": strip.scale}


def setup_camera(plan: dict) -> bpy.types.Object:
    settings = plan["settings"]
    target = Vector(settings["cameraTargetWorld"])
    angle = math.radians(settings["cameraElevationDegrees"])
    distance = 750.0
    camera_data = bpy.data.cameras.new("HobilarBatchCamera")
    camera = bpy.data.objects.new("HobilarBatchCamera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = target + Vector((0, -distance, distance * math.tan(angle)))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = settings["orthoScale"]
    camera_data.clip_end = distance * 10
    bpy.context.scene.camera = camera
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.render.resolution_x = scene.render.resolution_y = settings["canvasPixels"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    return camera


def orbit_camera(camera: bpy.types.Object, plan: dict, degrees: float) -> None:
    # The flag registration works in donor world space, so diagnostics orbit
    # the camera. Final beauty sprites must rotate the assembled unit against
    # fixed world lighting; Workbench does not encode that lighting choice.
    target = Vector(plan["settings"]["cameraTargetWorld"])
    angle = math.radians(plan["settings"]["cameraElevationDegrees"])
    distance = 750.0
    azimuth = math.radians(degrees)
    camera.location = target + Vector((distance * math.sin(azimuth),
                                       -distance * math.cos(azimuth),
                                       distance * math.tan(angle)))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()


def tint_groups(groups: dict[str, list[bpy.types.Object]]) -> None:
    colors = {
        "rider": (0.87, 0.86, 0.82, 1), "horse": (0.45, 0.29, 0.18, 1),
        "lance": (0.56, 0.48, 0.36, 1), "shield": (0.65, 0.68, 0.72, 1),
        "flag": (0.82, 0.10, 0.16, 1),
    }
    for kind, objects in groups.items():
        for obj in objects:
            if obj.type == "MESH":
                obj.color = colors[kind]


def remove_group(objects: list[bpy.types.Object]) -> None:
    for obj in objects:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)


def main() -> None:
    opt = args()
    plan = json.loads(opt.plan.resolve().read_text(encoding="utf-8"))
    if plan.get("schema") != "hobilar-batch-plan-v1":
        raise ValueError("Unknown Hobilar batch plan")
    if not 0 <= opt.direction < 8:
        raise ValueError("--direction must be 0..7")
    if opt.phase_review and not opt.only:
        raise ValueError("--phase-review requires --only to keep diagnostic bounded")
    out = opt.out.resolve()
    if out.exists() and ((out / "sample-manifest.json").exists() or list(out.glob("*.png"))):
        raise FileExistsError(out)
    out.mkdir(parents=True, exist_ok=True)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = setup_camera(plan)
    only = {name.strip() for name in opt.only.split(",") if name.strip()}
    selections = select_frames(plan, only, opt.direction, opt.phase_review)
    selected_by_action: dict[str, list[dict]] = {}
    for frame in selections:
        selected_by_action.setdefault(frame["action"], []).append(frame)
    action_by_name = {action["name"]: action for action in plan["actions"]}
    report = {"schema": "hobilar-batch-sample-v1", "plan": str(opt.plan.resolve()),
              "mode": "Workbench assembly diagnostic, not color/mask sprites",
              "flagRotationEnabled": not opt.no_flag_rotation,
              "frames": [], "warnings": []}
    for rider_name, chosen in selected_by_action.items():
        action = action_by_name[rider_name]
        rider = motion.import_gr2(SH2 / "models/light_cavalry.high.GR2",
                                  SH2 / "animations/soldier" / f"{rider_name}.GR2")
        horse = motion.import_gr2(SH2 / "animals/horse_light_cavalry.GR2",
                                  SH2 / "animals" / f"{action['horseClip']}.GR2")
        flag = motion.import_gr2(SH2 / "models" / f"{action['flagClip']}.GR2")
        lance = motion.import_gr2(SH2 / "models/light_cavalry_lance.GR2")
        shield = motion.import_gr2(SH2 / "models/light_cavalry_shield.GR2")
        groups = {"rider": rider, "horse": horse, "flag": flag,
                  "lance": lance, "shield": shield}
        rig = motion.rig_of(rider, "rider")
        timelines = {
            "rider": assign_action(rig, repeats=2 if rider_name == "lc_idle_1" else 1),
            "horse": assign_action(motion.rig_of(horse, "horse"),
                                   freeze="freeze" in action["horseTiming"]),
            "flag": assign_action(motion.rig_of(flag, "flag")),
        }
        # The shield follows the left forearm. The helper uses the donor prop
        # socket and points the lance's +Z spearhead toward the horse's front.
        hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
        hobilar_flag_mount.mount_lance_forward(rig, lance)
        flag_registration = hobilar_flag_mount.FlagRegistration(flag, lance)
        tint_groups(groups)
        for frame in chosen:
            orbit_camera(camera, plan, frame["turntableDegrees"])
            phase = frame["timeSeconds"] / action["durationSeconds"]
            timeline = 1 + min(1.0, phase) * 100
            bpy.context.scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
            flag_status = flag_registration.align_current_frame(rotate_trailing=not opt.no_flag_rotation)
            bpy.context.view_layer.update()
            shield_points = motion.mesh_vertices(shield)
            if not shield_points:
                raise RuntimeError("Shield has no evaluated geometry")
            shield_centroid = sum(shield_points, Vector()) / len(shield_points)
            shield_rig_local_x = (rig.matrix_world.inverted() @ shield_centroid).x
            if shield_rig_local_x <= 0:
                raise RuntimeError(f"Shield crossed to rider's right in {frame['key']}: x={shield_rig_local_x:.3f}")
            pivot = world_to_camera_view(bpy.context.scene, camera,
                                         Vector(plan["settings"]["groundAnchorWorld"]))
            expected = frame["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Ground pivot mismatch: {frame['key']}: {pivot.x}, {pivot.y}")
            visible = [o for objects in groups.values() for o in objects]
            projected = [world_to_camera_view(bpy.context.scene, camera, p)
                         for p in motion.mesh_vertices(visible)]
            limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                      [max(p.x for p in projected), max(p.y for p in projected)]]
            if any(v < 0 or v > 1 for pair in limits for v in pair):
                report["warnings"].append(f"{frame['key']}: geometry clips outside 512px canvas")
            destination = out / frame["candidateColorFile"]
            if destination.exists():
                raise FileExistsError(destination)
            bpy.context.scene.render.filepath = str(destination)
            bpy.ops.render.render(write_still=True)
            report["frames"].append({"key": frame["key"], "image": destination.name,
                                     "timelineFrame": round(timeline, 6),
                                     "sourceFrames": frame["sourceFrames"],
                                     "pivotBottomOrigin": [pivot.x, pivot.y],
                                     "projectedBounds": limits,
                                     "shieldRigLocalX": round(shield_rig_local_x, 3),
                                     "flagRegistration": flag_status,
                                     "timelines": timelines})
            print("HOBILAR_BATCH_SAMPLE=" + frame["key"], flush=True)
        remove_group(rider + horse + flag + lance + shield)
    (out / "sample-manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_BATCH_SAMPLE_MANIFEST=" + str(out / "sample-manifest.json"))


if __name__ == "__main__":
    main()
