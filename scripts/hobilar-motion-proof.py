"""Headless SH2 Hobilar rider/horse/flag motion audit; never installs assets.

Run through scripts/run-hobilar-motion-proof.ps1. The three donor actions are
mapped onto a common 100-frame *diagnostic* timeline. This is a visual proof of
motion and attachment, NOT the final in-game timing policy or an atlas bake.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
SH2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units")
ADDON = ROOT / "output" / "hobilar-gr2-importer"

# Horse pairs for stationary attacks are an intentionally frozen idle pose:
# Stronghold 2 provides no dedicated attack clip for the horse. Those pairs
# need visual review before any sprite bake.
PAIRS = (
    ("lc_idle_1", "lc_idle_1_flag", "horse_ha_idle_hoof", "phase"),
    ("lc_walk", "lc_walk_flag", "horse_ha_walk", "phase"),
    ("lc_canter", "lc_canter_flag", "horse_ha_canter", "phase"),
    ("lc_canter_lower_lance", "lc_canter_lance_dn_flag", "horse_ha_canter", "phase"),
    ("lc_canter_lance_down", "lc_canter_lance_atk_flag", "horse_ha_canter", "phase"),
    ("lc_canter_raise_lance", "lc_canter_lance_up_flag", "horse_ha_canter", "phase"),
    ("lc_canter_attack", "lc_canter_atk_flag", "horse_ha_canter", "phase"),
    ("lc_stationary_attack", "lc_stationary_atk_flag", "horse_ha_idle_look", "freeze"),
    ("lc_stationary_attack_left", "lc_stat_atk_lft_flag", "horse_ha_idle_look", "freeze"),
    ("lc_stationary_attack_right", "lc_stat_atk_right_flag", "horse_ha_idle_look", "freeze"),
    ("lc_walk_attack", "lc_walk_atk_flag", "horse_ha_walk", "phase"),
    ("lc_rear_up", "lc_rear_up_flag", "horse_ha_rear_up", "phase"),
    ("lc_death", "lc_death_flag", "horse_ha_death", "phase"),
)

RENDER_STATES = {"lc_idle_1", "lc_walk", "lc_stationary_attack", "lc_death"}
PHASES = (0.0, 0.25, 0.5, 0.75, 1.0)


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "output/sh2-hobilar/motion-proof")
    p.add_argument("--no-render", action="store_true")
    return p.parse_args(argv)


def import_gr2(path: Path, animation: Path | None = None) -> list[bpy.types.Object]:
    if not path.is_file():
        raise FileNotFoundError(path)
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path),
        animation_filepath=str(animation) if animation else "",
        scale=1.0,
        max_meshes=64,
        load_textures=False,
        flip_uv_v=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"GR2 import failed: {path}: {result}")
    return [o for o in bpy.data.objects if o not in before]


def rig_of(objects: list[bpy.types.Object], label: str) -> bpy.types.Object:
    rigs = [o for o in objects if o.type == "ARMATURE"]
    if len(rigs) != 1:
        raise RuntimeError(f"{label} imported {len(rigs)} armatures, expected one")
    return rigs[0]


def map_action(rig: bpy.types.Object, mode: str) -> dict:
    data = rig.animation_data
    action = data.action if data else None
    if action is None:
        raise RuntimeError(f"{rig.name} has no imported action")
    start, end = tuple(float(x) for x in action.frame_range)
    duration = float(action.get("gr2_duration", 0))
    time_step = float(action.get("gr2_time_step", 0))
    if end <= start:
        raise RuntimeError(f"{rig.name}: empty action {action.name}")
    # The donor action may be 39, 79, 141 or 441 frames long. An NLA strip
    # maps each to a common timeline without editing its original keyframes.
    data.action = None
    track = data.nla_tracks.new()
    track.name = "Hobilar proof normalized phase"
    strip = track.strips.new(action.name, 1, action)
    if mode == "freeze":
        # Inspect a quiet horse pose for the attack actions; this is provisional.
        strip.action_frame_start = min(start + 11.0, end - 1.0)
        strip.action_frame_end = strip.action_frame_start + 1.0
    else:
        strip.action_frame_start = start
        strip.action_frame_end = end
    strip.scale = 100.0 / (strip.action_frame_end - strip.action_frame_start)
    strip.extrapolation = "HOLD"
    return {
        "action": action.name,
        "range": [start, end],
        "durationSeconds": duration,
        "timeStepSeconds": time_step,
        "mapping": mode,
        "keyedBones": int(action.get("gr2_static_keyed_bones", -1)),
        "boneCount": len(rig.pose.bones),
    }


def mesh_vertices(objects: list[bpy.types.Object]) -> list[Vector]:
    # Evaluated geometry catches skinning; an object.bound_box does not.
    deps = bpy.context.evaluated_depsgraph_get()
    vertices: list[Vector] = []
    for original in objects:
        if original.type != "MESH":
            continue
        obj = original.evaluated_get(deps)
        mesh = obj.to_mesh()
        try:
            vertices.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        finally:
            obj.to_mesh_clear()
    return vertices


def bbox(points: list[Vector]) -> list[list[float]] | None:
    if not points:
        return None
    return [[round(min(p[i] for p in points), 3) for i in range(3)],
            [round(max(p[i] for p in points), 3) for i in range(3)]]


def socket_point(rig: bpy.types.Object, name: str) -> Vector | None:
    bone = rig.pose.bones.get(name)
    return rig.matrix_world @ bone.head if bone else None


def v3(v: Vector | None) -> list[float] | None:
    return [round(float(v[i]), 3) for i in range(3)] if v is not None else None


def sample(phase: float, groups: dict[str, list[bpy.types.Object]]) -> dict:
    bpy.context.scene.frame_set(round(1 + phase * 100))
    rider_rig = rig_of(groups["rider"], "rider")
    socket = socket_point(rider_rig, "Bip01 Prop1")
    right_hand = socket_point(rider_rig, "Bip01 R Hand")
    left_hand = socket_point(rider_rig, "Bip01 L Hand")
    all_points = {name: mesh_vertices(objects) for name, objects in groups.items()}
    flag_nearest = min(((p - socket).length for p in all_points["flag"]), default=None) if socket else None
    return {
        "phase": phase,
        "proofTimelineFrame": bpy.context.scene.frame_current,
        "bounds": {name: bbox(points) for name, points in all_points.items()},
        "propSocket": v3(socket),
        "rightHand": v3(right_hand),
        "leftHand": v3(left_hand),
        "nearestFlagVertexToPropSocket": round(flag_nearest, 3) if flag_nearest is not None else None,
        "flagVertexCount": len(all_points["flag"]),
    }


def setup_render(groups: dict[str, list[bpy.types.Object]]) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    colors = {
        "rider": (0.83, 0.83, 0.79, 1),
        "horse": (0.48, 0.31, 0.19, 1),
        "flag": (0.84, 0.08, 0.14, 1),
    }
    for group, objects in groups.items():
        for obj in objects:
            if obj.type == "MESH":
                obj.color = colors[group]
    all_points = mesh_vertices(groups["rider"]) + mesh_vertices(groups["horse"]) + mesh_vertices(groups["flag"])
    lo = Vector(tuple(min(p[i] for p in all_points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in all_points) for i in range(3)))
    center = (lo + hi) / 2
    span = hi - lo
    # Three-quarter diagnostic angle shows the horse's flank. It is not the
    # final world-sprite camera calibrated against native DE cavalry.
    azimuth = math.radians(45)
    elevation = math.radians(30)
    distance = max(span.length * 3, 1)
    direction = Vector((math.sin(azimuth) * math.cos(elevation),
                        -math.cos(azimuth) * math.cos(elevation), math.sin(elevation)))
    camera_data = bpy.data.cameras.new("HobilarMotionProofCamera")
    camera = bpy.data.objects.new("HobilarMotionProofCamera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = center + direction * distance
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = max(span.x, span.y, span.z) * 1.45
    camera_data.clip_end = distance * 10
    scene.camera = camera


def remove_import(objects: list[bpy.types.Object]) -> None:
    for obj in objects:
        if obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)


def main() -> None:
    args = arguments()
    out = args.out.resolve()
    if out.exists() and ((out / "motion-proof.json").exists() or list(out.glob("*.png"))):
        raise FileExistsError(f"Motion proof assets already exist: {out}")
    if not ADDON.is_dir():
        raise FileNotFoundError(f"Missing local GR2 importer: {ADDON}")
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    models, animals, anims = SH2 / "models", SH2 / "animals", SH2 / "animations/soldier"
    report = {"purpose": "donor motion and attachment diagnostic; no game asset installed",
              "sampling": "NLA strips map each donor action to phase 0..1 over proof frames 1..101; final timing unchosen",
              "actions": [], "warnings": []}
    for rider_name, flag_name, horse_name, horse_mode in PAIRS:
        rider = import_gr2(models / "light_cavalry.high.GR2", anims / f"{rider_name}.GR2")
        horse = import_gr2(animals / "horse_light_cavalry.GR2", animals / f"{horse_name}.GR2")
        flag = import_gr2(models / f"{flag_name}.GR2")
        groups = {"rider": rider, "horse": horse, "flag": flag}
        source = {
            "rider": map_action(rig_of(rider, "rider"), "phase"),
            "horse": map_action(rig_of(horse, "horse"), horse_mode),
            "flag": map_action(rig_of(flag, "flag"), "phase"),
        }
        sample_rows = [sample(phase, groups) for phase in PHASES]
        durations = [source[key]["durationSeconds"] for key in ("rider", "flag")]
        gaps = []
        if abs(durations[0] - durations[1]) > 0.03:
            gaps.append("rider/flag donor durations differ; normalized diagnostic phase does not resolve production timing")
        if horse_mode == "freeze":
            gaps.append("horse attack is a frozen idle pose; no SH2 horse attack clip was found")
        distances = [r["nearestFlagVertexToPropSocket"] for r in sample_rows]
        if any(d is None for d in distances):
            gaps.append("flag geometry/socket missing")
        elif max(distances) - min(distances) > 45:
            gaps.append("flag-to-rider distance changes substantially; pennant needs attachment review")
        action = {"riderClip": rider_name, "horseClip": horse_name, "flagClip": flag_name,
                  "source": source, "samples": sample_rows,
                  "flagSocketDistances": distances,
                  "gaps": gaps}
        report["actions"].append(action)
        for issue in gaps:
            report["warnings"].append(f"{rider_name}: {issue}")
        if not args.no_render and rider_name in RENDER_STATES:
            bpy.context.scene.frame_set(1)
            setup_render(groups)
            for phase in (0.0, 0.5, 1.0):
                bpy.context.scene.frame_set(round(1 + phase * 100))
                path = out / f"{rider_name}-phase-{int(phase * 100):03d}.png"
                bpy.context.scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                action.setdefault("frames", []).append(path.name)
            # Delete only this action's proof camera before the next import.
            camera = bpy.context.scene.camera
            bpy.context.scene.camera = None
            bpy.data.objects.remove(camera, do_unlink=True)
        remove_import(rider + horse + flag)
        print("HOBILAR_MOTION_ACTION=" + json.dumps({"clip": rider_name, "gaps": gaps, "flagSocketDistances": distances}))
    manifest = out / "motion-proof.json"
    manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("HOBILAR_MOTION_MANIFEST=" + str(manifest))


if __name__ == "__main__":
    main()
