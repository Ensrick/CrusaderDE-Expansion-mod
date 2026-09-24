"""Shared Blender scene builder for bounded Hobilar diagnostics (UNIT-05j/05r/05s).

Rebuilds the frozen v2 SH2 Hobilar assembly (rider, horse, lance, shield, action
pennant, camera, key/fill lights, neutral/team materials, boot taper, smoothing)
for any of the 13 donor rider actions, exactly as the frozen v2 target and the
UNIT-05l carry renderer do. Imported inside Blender only; never writes game files.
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
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location(
    "hobilar_scene_carry", ROOT / "scripts/render-hobilar-mounted-carry.py")
carry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(carry)
idle, target, base, proof, sample, motion, art = (carry.idle, carry.target, carry.base, carry.proof,
                                                  carry.sample, carry.motion, carry.art)
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import mount_lance_forward  # noqa: E402

TIP_LOCAL = Vector((0, 0, 286.79254))
_REGISTERED = False


def frozen_sources() -> tuple[dict, dict, dict]:
    if target.sha256(idle.JOB).lower() != idle.FROZEN_JOB_SHA256.lower():
        raise ValueError("Frozen v2 job changed")
    job = json.loads(idle.JOB.read_text(encoding="utf-8"))
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])).lower() != entry["sha256"].lower():
            raise ValueError(f"Frozen source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    return job, plan, {row["name"]: row for row in batch["actions"]}


def register_importer() -> None:
    global _REGISTERED
    if _REGISTERED:
        return
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    _REGISTERED = True


class HobilarScene:
    """One donor action assembled against the frozen v2 recipe."""

    def __init__(self, action_name: str, samples: int, with_flag: bool = True,
                 materials: bool = True, mount: str = "installed",
                 flag_clip: str | None = None):
        """mount="installed": frozen v2 aimed mounts (shield X down the imported forearm
        tail; spear tip along -Prop1 Y). mount="native": props rigid in SH2 bone space,
        prop-local frame == `Bip01 Prop1` / `Bip01 L Forearm` frame (identity)."""
        if mount not in ("installed", "native"):
            raise ValueError(mount)
        self.mount = mount
        register_importer()
        self.job, self.plan, actions = frozen_sources()
        if action_name not in actions:
            raise ValueError(f"Unknown donor action {action_name}")
        self.name = action_name
        self.action = actions[action_name]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.camera = sample.setup_camera(target.camera_settings(self.plan))
        proof.configure_cycles(samples)
        proof.scene_lighting()
        self.lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
        bpy.context.view_layer.update()
        self.bases = {obj.name: obj.matrix_world.copy() for obj in [self.camera] + self.lights}
        self.ortho = self.camera.data.ortho_scale
        files, geometry = self.plan["donorFiles"][action_name], self.plan["geometry"]
        self.rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
        self.horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
        flag_file = self.plan["donorFiles"][flag_clip or action_name]["flag"]["path"]
        self.flag = motion.import_gr2(Path(flag_file)) if with_flag else []
        self.lance = motion.import_gr2(Path(geometry["lance"]["path"]))
        self.shield = motion.import_gr2(Path(geometry["shield"]["path"]))
        self.groups = {"rider": self.rider, "horse": self.horse, "flag": self.flag,
                       "lance": self.lance, "shield": self.shield}
        self.rig = motion.rig_of(self.rider, "rider")
        self.horse_rig = motion.rig_of(self.horse, "horse")
        self.freeze_horse = "freeze" in self.action["horseTiming"]
        self.timelines = {
            "rider": sample.assign_action(self.rig, repeats=2 if action_name == "lc_idle_1" else 1),
            "horse": sample.assign_action(self.horse_rig, freeze=self.freeze_horse)}
        if with_flag:
            self.timelines["flag"] = sample.assign_action(motion.rig_of(self.flag, "flag"))
        self.rider_mesh = next(obj for obj in self.rider if obj.type == "MESH")
        art.taper_boots(self.rider_mesh, self.job["settings"]["bootScale"])
        for group in (self.rider, self.horse):
            for obj in group:
                if obj.type == "MESH":
                    art.smooth_mesh(obj, self.job["settings"]["smoothFactor"])
        bpy.context.scene.frame_set(1)
        self.import_matrices = {obj.name: obj.matrix_world.copy()
                                for obj in self.shield + self.lance if obj.type == "MESH"}
        hobilar_mount.mount(self.rig, self.shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount_lance_forward(self.rig, self.lance)
        self.lance_mesh = next(obj for obj in self.lance if obj.type == "MESH")
        self.shield_mesh = next(obj for obj in self.shield if obj.type == "MESH")
        self.lance_basis = self.lance_mesh.matrix_basis.copy()
        if mount == "native":
            for obj in (self.lance_mesh, self.shield_mesh):
                world = obj.matrix_world.copy()
                obj.parent = None
                obj.matrix_world = world
            self._place_native()
        if materials:
            texture = Path(self.job["sourceHashes"]["neutralDiffuse"]["path"])
            cross = Path(self.job["sourceHashes"]["frontCrossUvMask"]["path"])
            groups = dict(self.groups)
            if not with_flag:
                groups["flag"] = []
            if with_flag:
                proof.set_neutral_materials(self.groups, texture, cross)
            else:
                proof.preview.override_rider_texture(self.rider, texture, cross, "neutral")
                proof.preview.assign_basic_texture(
                    self.horse, motion.SH2 / "animals/horse_light_cavalry.dds", "HobilarHorseNative")
                proof.preview.assign_basic_texture(
                    self.lance + self.shield, motion.SH2 / "models/light_cavalry.dds",
                    "HobilarEquipmentNative")
            target.apply_shield_material_policy(self.groups, self.job, "beauty")
            if with_flag:
                art.set_white_flag(self.flag)
        scene = bpy.context.scene
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = self.job["settings"]["look"]

    def remount_installed(self) -> None:
        """Recompute the frozen v2 aimed shield/spear mounts at the rig's CURRENT pose
        (they are defined at whatever pose the rig has when mounting)."""
        for obj in self.shield + self.lance:
            if obj.type == "MESH":
                obj.parent = None
                obj.matrix_world = self.import_matrices[obj.name].copy()
        bpy.context.view_layer.update()
        hobilar_mount.mount(self.rig, self.shield, "Bip01 L Forearm", "X", log=lambda _: None)
        mount_lance_forward(self.rig, self.lance)
        self.lance_basis = self.lance_mesh.matrix_basis.copy()

    def _place_native(self) -> None:
        bpy.context.view_layer.update()
        self.lance_mesh.matrix_world = self.bone_world("Bip01 Prop1")
        self.shield_mesh.matrix_world = self.bone_world("Bip01 L Forearm")
        bpy.context.view_layer.update()

    def set_phase(self, fraction: Fraction) -> None:
        if self.mount == "installed":
            self.lance_mesh.matrix_basis = self.lance_basis.copy()
        timeline = Fraction(1) + 100 * fraction
        whole = timeline.numerator // timeline.denominator
        bpy.context.scene.frame_set(whole, subframe=float(timeline - whole))
        bpy.context.view_layer.update()
        if self.mount == "native":
            self._place_native()

    def orbit(self, turntable_degrees: float, focus: Vector | None = None,
              ortho_scale: float | None = None) -> None:
        """Co-orbit camera and lights like the frozen target; optionally pan/zoom the camera only."""
        rotation = Matrix.Rotation(math.radians(turntable_degrees), 4, "Z")
        for obj in [self.camera] + self.lights:
            obj.matrix_world = rotation @ self.bases[obj.name]
        if focus is not None:
            target_point = Vector(target.camera_settings(self.plan)["settings"]["cameraTargetWorld"])
            self.camera.matrix_world = Matrix.Translation(Vector(focus) - target_point) @ \
                self.camera.matrix_world
        self.camera.data.ortho_scale = ortho_scale or self.ortho
        bpy.context.view_layer.update()

    def spear(self) -> tuple[Vector, Vector]:
        return (self.lance_mesh.matrix_world @ Vector((0, 0, 0)),
                self.lance_mesh.matrix_world @ TIP_LOCAL)

    def bone_head(self, name: str) -> Vector:
        return self.rig.matrix_world @ self.rig.pose.bones[name].head

    def bone_world(self, name: str) -> Matrix:
        return self.rig.matrix_world @ self.rig.pose.bones[name].matrix

    def evaluated_vertices(self, obj: bpy.types.Object) -> list[Vector]:
        deps = bpy.context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        try:
            return [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
        finally:
            evaluated.to_mesh_clear()
