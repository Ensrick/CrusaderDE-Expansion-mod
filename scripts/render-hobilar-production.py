"""Render one gated Hobilar action into resumable raw beauty/mask/shadow frames.

Run only through run-hobilar-production.ps1. No atlas is packed or installed.
The donor assembly remains fixed so FlagRegistration works. Camera, key/fill
lights, and ground-shadow vector co-orbit for all eight facings; this retains
the fixed-light turntable's relative lighting under a rigid world rotation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def import_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


proof = import_script("hobilar_color_proof_helpers", ROOT / "scripts/render-hobilar-color-mask-proof.py")
sample = proof.sample
motion = proof.motion
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402

SHADOW_SLOPE = Vector((0.035, -0.09, 0.0))
GAME_EXE = "stronghold crusader definitive edition.exe"
SMOKE_KEYS = {"lc_idle_1_d00_f010", "lc_idle_1_d02_f010"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def game_running() -> bool:
    check = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True,
                           text=True, check=True)
    return any(row and row[0].strip().lower() == GAME_EXE
               for row in csv.reader(check.stdout.splitlines()))


def write_json_atomic(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--keys", required=True, help="Comma-separated bounded smoke keys")
    return parser.parse_args(argv)


def snapshot_materials(groups: dict) -> dict:
    return {obj.name: ([mat for mat in obj.data.materials],
                       [polygon.material_index for polygon in obj.data.polygons])
            for objects in groups.values() for obj in objects if obj.type == "MESH"}


def restore_materials(groups: dict, snapshot: dict) -> None:
    for objects in groups.values():
        for obj in objects:
            if obj.type != "MESH":
                continue
            materials, indices = snapshot[obj.name]
            obj.data.materials.clear()
            for material in materials:
                obj.data.materials.append(material)
            for polygon, index in zip(obj.data.polygons, indices):
                polygon.material_index = index


def projected_shadow_triangles(groups: dict, camera, size: int, direction: int) -> list:
    """Compact native-cavalry shadow: rider, horse, shield; no lance/flag."""
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    slope = Matrix.Rotation(math.radians(direction * 45), 4, "Z") @ SHADOW_SLOPE
    projected = []
    for kind in ("rider", "horse", "shield"):
        for original in groups[kind]:
            if original.type != "MESH" or original.hide_render:
                continue
            evaluated = original.evaluated_get(deps)
            mesh = evaluated.to_mesh()
            try:
                mesh.calc_loop_triangles()
                points = []
                for vertex in mesh.vertices:
                    world = evaluated.matrix_world @ vertex.co
                    height = max(0.0, world.z)
                    ground = Vector((world.x + slope.x * height,
                                     world.y + slope.y * height, 0.0))
                    point = world_to_camera_view(scene, camera, ground)
                    points.append([round(point.x * size, 4), round((1 - point.y) * size, 4)])
                projected.extend([[points[index] for index in triangle.vertices]
                                  for triangle in mesh.loop_triangles])
            finally:
                evaluated.to_mesh_clear()
    return projected


def complete_raw(meta_path: Path, raw: Path, key: str, job_sha: str) -> bool:
    if not meta_path.is_file():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("key") != key or meta.get("jobSha256") != job_sha:
            return False
        return all((raw / value["file"]).is_file() and
                   sha256(raw / value["file"]) == value["sha256"]
                   for value in meta["outputs"].values())
    except (ValueError, KeyError, OSError):
        return False


def render_png(path: Path) -> None:
    temp = path.with_name(path.stem + ".part.png")
    if temp.exists():
        temp.unlink()
    bpy.context.scene.render.filepath = str(temp)
    bpy.ops.render.render(write_still=True)
    if not temp.is_file():
        raise RuntimeError(f"Blender did not write {temp}")
    os.replace(temp, path)


def main() -> None:
    opt = args()
    if game_running():
        raise RuntimeError("SHCDE is running; refusing production render")
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-production-job-v1" or not job.get("reviewGateSha256"):
        raise ValueError("Missing reviewed Hobilar production job")
    if job.get("status") != "first-pass semantic donor frames only; no native atlas, pack or install":
        raise ValueError("Only an approved production candidate may enter this renderer")
    for name, digest in job["codeHashes"].items():
        if sha256(ROOT / name) != digest:
            raise ValueError(f"Pipeline code changed after job approval: {name}")
    for name, entry in job["sourceHashes"].items():
        if sha256(Path(entry["path"])) != entry["sha256"]:
            raise ValueError(f"Donor or art source changed after job approval: {name}")
    if job["reviewGateSha256"] != sha256(Path(job["reviewGateFile"])):
        raise ValueError("Review gate changed after job creation")
    gates = json.loads(Path(job["reviewGateFile"]).read_text(encoding="utf-8"))
    required = ("approvedWhiteFrontCrossSource", "thirteenDonorActionsPaired",
                "boundedFlagAndShieldProofReviewed", "boundedTeamMaskAndCompactShadowPassed",
                "firstPassScaleLightingPennantSelected")
    if gates.get("schema") != "hobilar-semantic-bake-evidence-v1" or any(
        gates.get("gates", {}).get(name) is not True for name in required
    ):
        raise ValueError("First-pass donor/art evidence is incomplete")
    plan_path = Path(job["plan"])
    if job["sourceHashes"]["plan"]["sha256"] != sha256(plan_path):
        raise ValueError("Batch plan changed after job creation")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    actions = {action["name"]: action for action in plan["actions"]}
    if opt.action not in actions:
        raise ValueError(f"Unknown action {opt.action}")
    action = actions[opt.action]
    frames = [frame for frame in plan["frames"] if frame["action"] == opt.action]
    requested = {key.strip() for key in opt.keys.split(",") if key.strip()}
    if requested != SMOKE_KEYS or opt.action != "lc_idle_1":
        raise ValueError("Only the two-facing idle smoke is enabled; full semantic bake is paused for a target-specific Knight plan")
    frames = [frame for frame in frames if frame["key"] in requested]
    if len(frames) != 2:
        raise ValueError("The two smoke keys are absent from the batch plan")
    raw = candidate / "raw"
    for sub in ("color", "mask", "shadow", "meta"):
        (raw / sub).mkdir(parents=True, exist_ok=True)
    job_sha = sha256(job_path)
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(plan)
    proof.configure_cycles(job["settings"]["cyclesSamples"])
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    # Blender may defer location/rotation_euler into matrix_world until the
    # view layer updates. Capturing early caches identity and loses the pivot.
    bpy.context.view_layer.update()
    base_matrices = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    rider = motion.import_gr2(motion.SH2 / "models/light_cavalry.high.GR2",
                              motion.SH2 / "animations/soldier" / f"{opt.action}.GR2")
    horse = motion.import_gr2(motion.SH2 / "animals/horse_light_cavalry.GR2",
                              motion.SH2 / "animals" / f"{action['horseClip']}.GR2")
    flag = motion.import_gr2(motion.SH2 / "models" / f"{action['flagClip']}.GR2")
    lance = motion.import_gr2(motion.SH2 / "models/light_cavalry_lance.GR2")
    shield = motion.import_gr2(motion.SH2 / "models/light_cavalry_shield.GR2")
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rider_rig = motion.rig_of(rider, "rider")
    sample.assign_action(rider_rig, repeats=2 if opt.action == "lc_idle_1" else 1)
    sample.assign_action(motion.rig_of(horse, "horse"), freeze="freeze" in action["horseTiming"])
    sample.assign_action(motion.rig_of(flag, "flag"))
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rider_rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rider_rig, lance)
    registration = FlagRegistration(flag, lance)
    texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
    uv_mask = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_neutral_materials(groups, texture, uv_mask)
    beauty_materials = snapshot_materials(groups)
    proof.set_mask_materials(groups, uv_mask)
    mask_materials = snapshot_materials(groups)
    scene = bpy.context.scene
    size = plan["settings"]["canvasPixels"]
    rendered = skipped = 0
    for frame in frames:
        key, direction = frame["key"], frame["direction"]
        meta_path = raw / "meta" / f"{key}.json"
        if complete_raw(meta_path, raw, key, job_sha):
            skipped += 1
            continue
        # Rotate the entire virtual view/lighting/shadow rig, not the donor.
        orbit = Matrix.Rotation(math.radians(direction * 45), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ base_matrices[obj.name]
        bpy.context.view_layer.update()
        phase = frame["timeSeconds"] / action["durationSeconds"]
        timeline = 1 + min(1.0, phase) * 100
        scene.frame_set(math.floor(timeline), subframe=timeline - math.floor(timeline))
        pennant = registration.align_current_frame(rotate_trailing=False)
        if pennant["rootError"] > 0.05:
            raise RuntimeError(f"Detached pennant in {key}: {pennant}")
        pennant_scale = job["settings"]["pennantScale"]
        if pennant_scale != 1.0:
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale_about_root = (Matrix.Translation(root) @ Matrix.Scale(pennant_scale, 4) @
                                Matrix.Translation(-root))
            for obj in flag:
                obj.matrix_world = scale_about_root @ obj.matrix_world
            bpy.context.view_layer.update()
            scaled_root, _ = registration._flag_root_tip()
            if (scaled_root - root).length > 0.05:
                raise RuntimeError(f"Pennant scale detached the cloth from the shaft in {key}")
        pivot = world_to_camera_view(scene, camera, Vector(frame["groundAnchorWorld"]))
        expected = frame["groundPivotBottomOriginNormalized"]
        if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
            raise RuntimeError(f"Ground pivot changed in {key}: {pivot.x}, {pivot.y}")
        visible = [obj for objects in groups.values() for obj in objects]
        projected = [world_to_camera_view(scene, camera, vertex)
                     for vertex in motion.mesh_vertices(visible)]
        limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                  [max(p.x for p in projected), max(p.y for p in projected)]]
        if any(value <= 0 or value >= 1 for pair in limits for value in pair):
            raise RuntimeError(f"Geometry touches 512px canvas edge in {key}: {limits}")
        shadow = projected_shadow_triangles(groups, camera, size, direction)
        shadow_path = raw / "shadow" / f"{key}.json"
        write_json_atomic(shadow_path, {"triangles": shadow, "groups": ["rider", "horse", "shield"],
                                        "shadowSlopeWorld": list(orbit @ SHADOW_SLOPE)})
        color_path = raw / "color" / f"{key}.png"
        mask_path = raw / "mask" / f"{key}_m.png"
        restore_materials(groups, beauty_materials)
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "Medium High Contrast"
        render_png(color_path)
        restore_materials(groups, mask_materials)
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        render_png(mask_path)
        outputs = {
            "color": {"file": str(color_path.relative_to(raw)), "sha256": sha256(color_path)},
            "mask": {"file": str(mask_path.relative_to(raw)), "sha256": sha256(mask_path)},
            "shadow": {"file": str(shadow_path.relative_to(raw)), "sha256": sha256(shadow_path)},
        }
        write_json_atomic(meta_path, {"schema": "hobilar-raw-frame-v1", "key": key,
                                      "jobSha256": job_sha, "action": opt.action,
                                      "direction": direction, "sampleIndex": frame["sampleIndex"],
                                      "sourceFrames": frame["sourceFrames"],
                                      "pivotBottomOrigin": [pivot.x, pivot.y],
                                      "projectedBounds": limits, "pennant": pennant,
                                      "pennantScale": pennant_scale,
                                      "shadowGroups": ["rider", "horse", "shield"],
                                      "shadowTriangleCount": len(shadow), "outputs": outputs})
        rendered += 1
        print(f"HOBILAR_PRODUCTION_RAW={key}", flush=True)
    print(json.dumps({"action": opt.action, "rendered": rendered, "skipped": skipped,
                      "expected": len(frames)}, indent=2), flush=True)


if __name__ == "__main__":
    main()
