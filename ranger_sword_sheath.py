"""ART-07: put the sword IN the scabbard whenever the Ranger is not in melee.

The author, 2026-09-22: "when they're not in melee, they should have their sword sheathed. This
means that we should see the hilt of the sword perfectly aligned with their sheath" and "on melee
attack animations, you should not see the sword in it's sheath".

What the bake did before: `sword.hide_render = not melee`. The sword exists only in the hand, so
every walk, idle, run, draw and death frame showed an **empty scabbard**.

There is one sword mesh, so both halves of the request fall out of moving it rather than copying
it: in melee it rides the right-hand prop socket as it always has, and the scabbard is correctly
empty; outside melee it is placed in the scabbard instead, hilt proud of the mouth.

Everything here is measured from the meshes at bake time, nothing is hardcoded to a pose:

  * the scabbard is body component 10 (11 Pelvis-weighted vertices). Its axis, mouth and tip come
    from an SVD of those vertices in the current pose, with the axis oriented downward because a
    scabbard hangs: measured mouth `(18.5, -36.4, 135.8)`, tip `(38.9, 35.1, 58.2)`, length 107.5.
  * the sword lies along its own local **Z**, pommel at -15.2, guard at 9.4, point at 126.8, so
    the blade is **117.5** long.

Which immediately exposes a problem the eye would have caught later: **the blade is longer than
the scabbard**, by about 9%. A scabbard shorter than its own blade cannot be drawn as anything but
wrong, so `SCABBARD_LENGTH_FACTOR` lengthens component 10 enough to take the blade with a margin,
and `fit()` asserts it rather than trusting the arithmetic.

The transform is built so that the sword's blade axis lies along the scabbard's axis, its guard
sits at the scabbard mouth, and its flat is rolled onto the scabbard's own flat - which is what
"perfectly aligned" has to mean geometrically. It is then expressed in **Pelvis-local** space, so
it rides the hip through every clip without being re-solved per frame.

Imported inside Blender only.
"""
import numpy as np
import bpy
from mathutils import Matrix, Vector

# Body component 10, the hip scabbard, as recorded in output/ranger-bow-preview/donor-inspection.json.
SCABBARD_VERTICES = (22, 23, 24, 25, 26, 27, 28, 29, 30, 41, 42)
# The donor sword's blade faces, the same set ranger's readable-sword profile widens.
BLADE_VERTICES = frozenset(range(90, 99)) | frozenset(range(161, 172))
PELVIS_CANDIDATES = ('Bip01 Pelvis', 'Bip01 Spine', 'Bip01')
# Enough scabbard to take a 117.5 blade with a margin; see the module docstring.
SCABBARD_LENGTH_FACTOR = 1.20
SCABBARD_CROSS_FACTOR = 1.22
# How far the guard stands proud of the mouth, in donor units. The hilt must read as a hilt.
GUARD_STANDOFF = 2.0
# ART-16 seated fit: the guard's underside rests this far INTO the mouth (negative = deeper), so
# the blade's shoulder is inside the scabbard lip rather than level with it. Measured with
# scripts/render-part-masks.py --all-sheathed + count-visible-blade.py over 272 sampled non-melee
# poses (4 per clip and facing): legacy 2.0 proud + SVD axis 529 blade pixels showing (max 6 in one
# pose); tube-centred at 0.0 -> 123 (max 2); -1.5 -> 39; -3.0 -> 17 (max 2, 14 poses). Widening the
# scabbard to x1.32 made it worse (65). Override with RANGER_SWORD_SEAT_STANDOFF for probes.
import os
SEATED_STANDOFF = float(os.environ.get('RANGER_SWORD_SEAT_STANDOFF', '-3.0'))


def _principal(points):
    """Centroid, primary and secondary axes of a point cloud."""
    centroid = points.mean(0)
    _, _, vt = np.linalg.svd(points - centroid)
    return centroid, vt[0], vt[1]


def rings(pts):
    """The scabbard's own tube: mouth ring, body ring and tip, from its 11 vertices.

    ART-16. The SVD centroid of all 11 vertices sits off the tube's centre line (the lone tip vertex
    and the asymmetric diamond section pull it), so a blade centred on it rode 1.2 units to one side
    of the mouth's centre and poked through there. The tube is three clusters along the axis: a
    four-corner mouth ring, a four-corner body ring about 100 units down, and a single tip vertex.
    """
    centroid, axis, flat = _principal(pts)
    if axis[2] > 0:
        axis = -axis
    proj = (pts - centroid) @ axis
    uniq = lambda m: np.unique(np.round(pts[m], 4), axis=0)
    mouth_ring = uniq(proj < proj.min() + 5)
    body_ring = uniq((proj > proj.min() + 5) & (proj < proj.max() - 5))
    return mouth_ring, body_ring, pts[int(np.argmax(proj))], flat


def measure(rig, body, sword, log=print, seat=False, standoff=None):
    """Solve the sheathed placement. Returns (pelvis-local matrix, provenance dict).

    `seat=True` (ART-16) centres the blade on the scabbard tube (mouth ring -> body ring) instead of
    the off-centre SVD fit, and seats the guard at the mouth (`standoff`, default 0.0) instead of
    2 units proud, which left the blade's shoulder showing above the mouth - the "sword sits a bit
    high" the author saw. seat=False reproduces every earlier bake.
    """
    standoff = (SEATED_STANDOFF if seat else GUARD_STANDOFF) if standoff is None else standoff
    bone_name = next((n for n in PELVIS_CANDIDATES if n in rig.pose.bones), None)
    if bone_name is None:
        raise RuntimeError(f'none of {PELVIS_CANDIDATES} on {rig.name}; the donor rig changed')

    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        pts = np.array([list(body.matrix_world @ mesh.vertices[i].co) for i in SCABBARD_VERTICES])
    finally:
        evaluated.to_mesh_clear()

    centroid, axis, flat = _principal(pts)
    if axis[2] > 0:            # a scabbard hangs: orient the axis mouth -> tip
        axis = -axis
    proj = (pts - centroid) @ axis
    mouth = centroid + axis * proj.min()
    if seat:
        mouth_ring, body_ring, _, flat = rings(pts)
        mouth = mouth_ring.mean(0)
        axis = body_ring.mean(0) - mouth
        axis = axis / np.linalg.norm(axis)
        proj = (pts - mouth) @ axis
    tip = (mouth if seat else centroid) + axis * proj.max()
    scabbard_length = float(proj.max() - proj.min())

    local = np.array([list(v.co) for v in sword.data.vertices])
    blade = local[sorted(BLADE_VERTICES)]
    long_axis = int(np.argmax(local.max(0) - local.min(0)))
    # Which end is the point? Measured, not assumed - the donor could be modelled either way.
    low, high = float(local[:, long_axis].min()), float(local[:, long_axis].max())
    blade_mean = float(blade[:, long_axis].mean())
    point = high if abs(blade_mean - high) < abs(blade_mean - low) else low
    # The guard is the widest cross section; everything beyond it toward the point is blade.
    cross = np.delete(np.arange(3), long_axis)
    width = np.linalg.norm(local[:, cross] - local[:, cross].mean(0), axis=1)
    guard = float(local[int(np.argmax(width)), long_axis])
    blade_length = abs(point - guard)
    if blade_length > scabbard_length:
        raise RuntimeError(
            f'blade is {blade_length:.2f} but the scabbard is only {scabbard_length:.2f}; raise '
            f'SCABBARD_LENGTH_FACTOR (currently {SCABBARD_LENGTH_FACTOR}) before baking')

    # The blade's own centreline and flat, in sword-local space.
    blade_centre = blade.mean(0)
    # Guard -> point, so the rotation sends the blade DOWN the scabbard, never the hilt.
    source_long = np.zeros(3); source_long[long_axis] = 1.0 if point > guard else -1.0
    residual = blade - blade_centre - np.outer((blade - blade_centre) @ source_long, source_long)
    if np.linalg.norm(residual) < 1e-9:
        source_flat = np.zeros(3); source_flat[cross[0]] = 1.0
    else:
        _, _, vt = np.linalg.svd(residual)
        source_flat = vt[0]

    rotation = _basis(axis, flat) @ np.linalg.inv(_basis(source_long, source_flat))
    # Anchor: the point on the blade centreline level with the guard goes to the mouth, pulled
    # back along the axis so the guard stands proud rather than sitting flush in the throat.
    anchor = blade_centre.copy()
    anchor[long_axis] = guard
    placement = np.eye(4)
    placement[:3, :3] = rotation
    placement[:3, 3] = mouth - axis * standoff - rotation @ anchor

    world = Matrix([list(row) for row in placement])
    pelvis = rig.matrix_world @ rig.pose.bones[bone_name].matrix
    local_matrix = pelvis.inverted() @ world

    log(f'sword sheath solved on {bone_name!r}: scabbard length {scabbard_length:.2f}, blade '
        f'{blade_length:.2f}, mouth {mouth.round(2)}, standoff {standoff}, seated {seat}')
    return local_matrix, {
        'bone': bone_name, 'scabbardLength': scabbard_length, 'bladeLength': blade_length,
        'scabbardMouth': list(mouth), 'scabbardTip': list(tip), 'scabbardAxis': list(axis),
        'guardLocal': guard, 'pointLocal': point, 'guardStandoff': standoff, 'seated': seat,
        'scabbardLengthFactor': SCABBARD_LENGTH_FACTOR,
        'scabbardCrossFactor': SCABBARD_CROSS_FACTOR,
    }


def _basis(primary, secondary):
    """Orthonormal 3x3 whose first column is `primary` and second is `secondary` made orthogonal."""
    a = np.asarray(primary, dtype=float)
    a = a / np.linalg.norm(a)
    b = np.asarray(secondary, dtype=float)
    b = b - a * (b @ a)
    if np.linalg.norm(b) < 1e-9:
        b = np.cross(a, (1.0, 0.0, 0.0))
        if np.linalg.norm(b) < 1e-9:
            b = np.cross(a, (0.0, 1.0, 0.0))
    b = b / np.linalg.norm(b)
    return np.column_stack((a, b, np.cross(a, b)))


def sheathe(rig, sword, local_matrix, bone_name):
    """Place the sword in the scabbard for this frame. Call AFTER frame_set."""
    for c in sword.constraints:
        c.mute = True
    sword.matrix_world = (rig.matrix_world @ rig.pose.bones[bone_name].matrix) @ local_matrix


def draw(sword):
    """Hand the sword back to the right-hand prop socket, for melee frames."""
    for c in sword.constraints:
        c.mute = False
