"""Mount the SH2 Hobilar's lance and shield onto the rider's rig.

Stage 2 of `HOBILAR_STATUS.md`. The props import detached because they are authored in their own
local space, not posed into rider space - measured by `scripts/probe-hobilar-attachment.py`:

  * the rider rig `Bip01` carries a dedicated socket bone **`Bip01 Prop1`**, on the right side
    beside `Bip01 R Hand` and pointing along +Y (forward);
  * the **lance** (`LC_lance02`, 28 verts) lies along its own local **Z**, spanning -153.4 to
    +286.8 about an origin that sits at the couched grip;
  * the **shield** (`Object01`, 50 verts) is an 87x87 disc whose origin is an arm-strap position
    13 units in from one edge.

So each prop is parented to a bone and given a rest transform that puts its own origin on that
bone and aims its own long axis down the bone. Nothing is solved or fitted.

What this module does NOT claim, and what only a render can settle: the roll of the lance about
its own axis, which end reads as the tip once mounted, whether the shield faces outward, and
whether either clips the horse through the full clip set. `verify()` returns the measurements that
make those checkable rather than assumed.

Imported inside Blender only.
"""
import math

import bpy
from mathutils import Matrix, Vector

LANCE_SOCKET = 'Bip01 Prop1'
SHIELD_SOCKET = 'Bip01 L Forearm'
# Each prop's own long axis, from the measured bounding boxes.
LANCE_AXIS = 'Z'
SHIELD_AXIS = 'X'


def _aim(from_axis, to_vector):
    """Rotation taking a prop's own long axis onto a bone's direction."""
    source = Vector((1, 0, 0)) if from_axis == 'X' else \
             Vector((0, 1, 0)) if from_axis == 'Y' else Vector((0, 0, 1))
    return source.rotation_difference(to_vector.normalized()).to_matrix().to_4x4()


def mount(rig, prop_objects, socket, axis, roll_degrees=0.0, slide=0.0, log=print):
    """Parent `prop_objects` to `socket` on `rig`, aiming `axis` down the bone.

    `roll_degrees` spins the prop about its own long axis; `slide` moves it along that axis, in
    donor units, so a grip can be nudged without editing the mesh. Both default to no change.
    """
    bone = rig.pose.bones.get(socket)
    if bone is None:
        raise RuntimeError(f'{socket!r} not found on {rig.name}; the donor rig changed')
    head = rig.matrix_world @ bone.head
    direction = (rig.matrix_world @ bone.tail) - head
    if direction.length < 1e-6:
        raise RuntimeError(f'{socket!r} has zero length; cannot aim a prop down it')

    source = Vector((1, 0, 0)) if axis == 'X' else \
             Vector((0, 1, 0)) if axis == 'Y' else Vector((0, 0, 1))
    rotation = _aim(axis, direction) @ Matrix.Rotation(math.radians(roll_degrees), 4, source)
    placement = Matrix.Translation(head + direction.normalized() * slide) @ rotation

    meshes = [o for o in prop_objects if o.type == 'MESH']
    for obj in meshes:
        obj.matrix_world = placement @ obj.matrix_world
        obj.parent = rig
        obj.parent_type = 'BONE'
        obj.parent_bone = socket
        obj.matrix_parent_inverse = (rig.matrix_world @ bone.matrix).inverted()
    log(f'mounted {[o.name for o in meshes]} to {socket!r}: aimed {axis} down the bone, '
        f'roll {roll_degrees} deg, slide {slide}')
    return {'socket': socket, 'axis': axis, 'rollDegrees': roll_degrees, 'slide': slide,
            'boneHead': list(head), 'boneDirection': list(direction.normalized()),
            'meshes': [o.name for o in meshes]}


def verify(rig, lance_objects, shield_objects, horse_objects=(), log=print):
    """Measurements that make the unprovable parts checkable instead of assumed."""
    def bounds(objects):
        pts = [o.matrix_world @ Vector(c) for o in objects if o.type == 'MESH' for c in o.bound_box]
        if not pts:
            return None, None
        return (Vector(tuple(min(p[i] for p in pts) for i in range(3))),
                Vector(tuple(max(p[i] for p in pts) for i in range(3))))

    report = {}
    chest = rig.pose.bones.get('Bip01 Spine1') or rig.pose.bones.get('Bip01 Spine')
    centre = rig.matrix_world @ chest.head if chest else Vector((0, 0, 0))
    for label, objects in (('lance', lance_objects), ('shield', shield_objects)):
        lo, hi = bounds(objects)
        if lo is None:
            continue
        mid = (lo + hi) / 2
        report[label] = {
            'bbox': [list(lo), list(hi)],
            # Forward is +Y in this rig, so a couched lance should reach well past the rider.
            'reachForwardOfChest': hi.y - centre.y,
            'reachBehindChest': centre.y - lo.y,
            # The shield belongs on the rider's left, which is +X here.
            'sideOfChest': 'left(+X)' if mid.x > centre.x else 'right(-X)',
            'lowestPoint': lo.z,
        }
    hlo, hhi = bounds(horse_objects)
    if hlo is not None:
        report['horse'] = {'bbox': [list(hlo), list(hhi)]}
        for label in ('lance', 'shield'):
            if label not in report:
                continue
            lo = Vector(report[label]['bbox'][0])
            hi = Vector(report[label]['bbox'][1])
            overlap = [max(0.0, min(hi[i], hhi[i]) - max(lo[i], hlo[i])) for i in range(3)]
            report[label]['horseBoxOverlap'] = overlap
            report[label]['intersectsHorseBox'] = all(v > 0 for v in overlap)
    for label, entry in report.items():
        log(f'{label}: {entry}')
    return report
