"""Align the SH2 Hobilar's separate lance and animated cloth pennant in Blender.

Call after importing the rider, the separate `light_cavalry_lance.GR2`, and the
matching `lc_*_flag.GR2`. For each animation frame, call `scene.frame_set`, then
`registration.align_current_frame()`. Camera orbit is recommended for facings;
the donor objects can stay in their native coordinate system.

The pennant mesh has an Armature modifier but is not parented to its armature.
Both imported flag objects must receive the same rigid world transform.
"""

from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

SOCKET = "Bip01 Prop1"
# Measured from `light_cavalry_lance.GR2`'s actual shaft section at SH2 idle
# frame 12; see output/sh2-hobilar/gr2-smoke/flag-attach-frame12.json.
FLAG_ANCHOR_LANCE_LOCAL = Vector((-2.7856, -1.4728, -34.3194))
FLAG_ROOT_LOWER_INDEX = 0
FLAG_ROOT_UPPER_INDEX = 4
FLAG_TIP_LOWER_INDEX = 1
FLAG_TIP_UPPER_INDEX = 3


def mount_lance_forward(rider_rig, lance_objects, socket: str = SOCKET) -> dict:
    """Mount spear +Z tip toward the horse's front, opposite Prop1 direction.

    Call once at a known rider pose, before sampling frames. The lance mesh is
    then bone-parented and follows Prop1 through the rider action.
    """
    bone = rider_rig.pose.bones.get(socket)
    if bone is None:
        raise RuntimeError(f"Rider has no {socket!r} socket")
    head = rider_rig.matrix_world @ bone.head
    direction = (rider_rig.matrix_world @ bone.tail - head).normalized()
    rotation = Vector((0, 0, 1)).rotation_difference(-direction).to_matrix().to_4x4()
    placement = Matrix.Translation(head) @ rotation
    meshes = [o for o in lance_objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No lance mesh imported")
    for obj in meshes:
        obj.matrix_world = placement @ obj.matrix_world
        obj.parent = rider_rig
        obj.parent_type = "BONE"
        obj.parent_bone = socket
        obj.matrix_parent_inverse = (rider_rig.matrix_world @ bone.matrix).inverted()
    bpy.context.view_layer.update()
    return {"socket": socket, "spearheadDirection": list(-direction),
            "lanceMeshes": [obj.name for obj in meshes]}


class FlagRegistration:
    """Rigidly place the animated cloth root on a fixed point of the spear.

    The donor flag's bone deformation remains intact. Each call starts from
    original object matrices, so the transform never accumulates across frames.
    Construct a fresh instance per action-specific flag import. If objects are
    rotated for facings, construct after that rotation or use camera orbit.
    """

    def __init__(self, flag_objects, lance_objects, anchor_local=FLAG_ANCHOR_LANCE_LOCAL):
        self.flag_objects = list(flag_objects)
        self.flag_meshes = [o for o in self.flag_objects if o.type == "MESH"]
        self.lance_meshes = [o for o in lance_objects if o.type == "MESH"]
        if len(self.flag_meshes) != 1 or len(self.lance_meshes) != 1:
            raise RuntimeError("Expected one pennant mesh and one lance mesh")
        self.flag_mesh = self.flag_meshes[0]
        self.lance_mesh = self.lance_meshes[0]
        if any(o.parent is not None for o in self.flag_objects):
            raise RuntimeError("FlagRegistration expects unparented imported flag objects")
        self.base_matrices = {o.name: o.matrix_world.copy() for o in self.flag_objects}
        self.anchor_local = Vector(anchor_local)
        if len(self.flag_mesh.data.polygons) != 18:
            raise RuntimeError("Unexpected Hobilar pennant topology; inspect before tinting")

    def _flag_root_tip(self):
        deps = bpy.context.evaluated_depsgraph_get()
        obj = self.flag_mesh.evaluated_get(deps)
        mesh = obj.to_mesh()
        try:
            if len(mesh.vertices) != 22:
                raise RuntimeError("Unexpected Hobilar pennant vertex count")
            transform = obj.matrix_world
            root = (transform @ mesh.vertices[FLAG_ROOT_LOWER_INDEX].co +
                    transform @ mesh.vertices[FLAG_ROOT_UPPER_INDEX].co) / 2
            tip = (transform @ mesh.vertices[FLAG_TIP_LOWER_INDEX].co +
                   transform @ mesh.vertices[FLAG_TIP_UPPER_INDEX].co) / 2
            return root, tip
        finally:
            obj.to_mesh_clear()

    def align_current_frame(self, rotate_trailing: bool = False) -> dict:
        """Place cloth on the mounted spear at the scene's current action frame.

        Returns a small diagnostic for atlas validation. The cloth's 18 faces
        are all fabric and may all receive DE team-mask R; the separate lance
        must receive R=0. Donor orientation is preserved by default; forcing
        the cloth axis to trail the spear made mid-attack poses spike upward.
        """
        for obj in self.flag_objects:
            obj.matrix_world = self.base_matrices[obj.name].copy()
        bpy.context.view_layer.update()
        root, tip = self._flag_root_tip()
        target = self.lance_mesh.matrix_world @ self.anchor_local
        cloth_axis = (tip - root).normalized()
        lance_tip_axis = (self.lance_mesh.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        trailing_axis = -lance_tip_axis
        if rotate_trailing:
            rotation_quat = cloth_axis.rotation_difference(trailing_axis)
            rotation = rotation_quat.to_matrix().to_4x4()
            angle = math.degrees(rotation_quat.angle)
        else:
            rotation = Matrix.Identity(4)
            angle = 0.0
        delta = Matrix.Translation(target) @ rotation @ Matrix.Translation(-root)
        for obj in self.flag_objects:
            obj.matrix_world = delta @ self.base_matrices[obj.name]
        bpy.context.view_layer.update()
        placed_root, placed_tip = self._flag_root_tip()
        return {
            "frame": bpy.context.scene.frame_current,
            "target": [round(float(v), 3) for v in target],
            "rootAfter": [round(float(v), 3) for v in placed_root],
            "rootError": round((placed_root - target).length, 5),
            "clothTrailingDot": round((placed_tip - placed_root).normalized().dot(trailing_axis), 5),
            "rigidRotationDegrees": round(angle, 3),
            "teamSelectedFaces": len(self.flag_mesh.data.polygons),
        }
