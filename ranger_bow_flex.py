"""Production bow: longer limbs, lighter wood, a real string, and flex while drawing.

ART-01. Derived from the reviewed preview in `prototype_ranger_bow.py`, which produced the
look the user approved but was **preview-only**: it was never connected to the production
render path, so every baked atlas so far carries a rigid, string-less donor bow.

This module is that same construction as an importable step, so `render_ranger_refinement.py`
can install it before baking. It is imported inside Blender only.

What it does to the scene, all confined to the RangerBow object:
  * lengthens the two limbs about the untouched central grip;
  * appends two six-sided cord segments to the bow mesh, so the existing renderer picks the
    string up in beauty, team mask and the projected ground shadow with no extra plumbing;
  * lightens the donor wood;
  * installs a frame handler that, on every frame the renderer sets, finds the arrow nock and
    solves the limb bend that keeps the cord at its rest length - bending as the shot is drawn
    and relaxing on release.

The body mesh, the rig, the arrow transform, the camera and the lighting are never touched.
"""
import json, math
import numpy as np
import bpy
from bpy.app.handlers import persistent
from mathutils import Matrix, Vector

# Donor shaft-tail centre in arrow-local space; the arrow transform itself is never modified.
NOCK_LOCAL = Vector((.16, 0, -19.31))
STRING_RADIUS = .8
WOOD_RGB_MULTIPLIER = (1.32, 1.45, 1.20)
STRING_LINEAR_RGBA = [.57, .49, .36, 1]
# Limb rings, tip-most first on each side. Ring 0 of each side is the grip and never moves.
RINGS = ([[16, 17, 18, 19], [12, 13, 14, 15], [8, 9, 10, 11], [4, 5, 6, 7], [0, 1, 2, 3]],
         [[36, 37, 38, 39], [32, 33, 34, 35], [28, 29, 30, 31], [24, 25, 26, 27], [20, 21, 22, 23]])
ORIGINAL_VERTEX_COUNT, FLEXED_VERTEX_COUNT = 54, 78
# Draw-detection bounds, in donor world units against a ~200-unit rest string.
MIN_DRAW = 1.0            # below this the nock is effectively on the rest line: no draw
MAX_DRAW = 120.0          # beyond this the arrow is stowed or in flight, not nocked
MAX_BEND_DEGREES = 40.0   # limb travel limit
STRING_TOLERANCE = 0.75   # cord must still measure its rest length for a nock to be real


def install(scene, bow_json_path, limb_length=1.12, limb_cross=1.08, log=print):
    """Rebuild the bow and install the flex handler. Returns a provenance dict."""
    bow = bpy.data.objects.get('RangerBow')
    if bow is None:
        raise RuntimeError('RangerBow not found; the scene is not the Ranger actions scene.')
    if len(bow.data.vertices) != ORIGINAL_VERTEX_COUNT:
        raise RuntimeError(f'RangerBow has {len(bow.data.vertices)} vertices, expected '
                           f'{ORIGINAL_VERTEX_COUNT}; the flex is already installed or the mesh changed.')

    original = np.array(json.loads(open(bow_json_path, encoding='utf8').read())['positions'])
    centers = [[original[ids].mean(0) for ids in side] for side in RINGS]
    membership = {i: (side, j) for side, rs in enumerate(RINGS) for j, ids in enumerate(rs) for i in ids}
    # Vertices 40-53 are not in a ring; bind each to its nearest ring vertex so it travels with it.
    for i in range(40, ORIGINAL_VERTEX_COUNT):
        membership[i] = membership[int(np.argmin(np.linalg.norm(original[:40] - original[i], axis=1)))]

    def geometry(angle):
        """Limb shape at a given tip bend. Returns vertex positions and the two tip centres."""
        result = original.copy()
        newcenters = []
        for side, rs in enumerate(RINGS):
            sign = 1 if side == 0 else -1
            c = [centers[side][0].copy()]
            for j in range(1, 5):
                rotation = np.array(Matrix.Rotation(-sign * angle * (j - .5) / 4, 3, 'Y'))
                c.append(c[-1] + rotation @ (centers[side][j] - centers[side][j - 1]) * limb_length)
            newcenters.append(c)
        for i, (side, j) in membership.items():
            if j == 0:
                continue
            sign = 1 if side == 0 else -1
            rotation = np.array(Matrix.Rotation(-sign * angle * j / 4, 3, 'Y'))
            result[i] = newcenters[side][j] + rotation @ (original[i] - centers[side][j]) * limb_cross
        return result, np.array([newcenters[0][-1], newcenters[1][-1]])

    rest, resttips = geometry(0)
    restcenter = resttips.mean(0)
    restlength = float(np.linalg.norm(resttips[0] - resttips[1]))
    grip_ids = [i for i, (_, j) in membership.items() if j == 0]
    assert np.array_equal(rest[grip_ids], original[grip_ids]), 'the grip must not move'

    mesh = bow.data
    old_uv = [tuple(x.uv) for x in mesh.uv_layers.active.data]
    faces = [list(p.vertices) for p in mesh.polygons]
    old_face_count = len(faces)
    newverts = rest.tolist() + [[0, 0, 0] for _ in range(24)]
    for segment in range(2):
        base = ORIGINAL_VERTEX_COUNT + segment * 12
        for i in range(6):
            j = (i + 1) % 6
            faces.extend([[base + i, base + j, base + 6 + j], [base + i, base + 6 + j, base + 6 + i]])
    mesh.clear_geometry()
    mesh.from_pydata(newverts, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name='UVMap') if not mesh.uv_layers else mesh.uv_layers.active
    for i, value in enumerate(old_uv):
        uv.data[i].uv = value

    wood = bow.data.materials[0].copy()
    wood.name = 'Ranger bow wood (lightened)'
    bow.data.materials.clear()
    bow.data.materials.append(wood)
    shader = next(n for n in wood.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = next(n for n in wood.node_tree.nodes if n.type == 'TEX_IMAGE')
    multiply = wood.node_tree.nodes.new('ShaderNodeVectorMath')
    multiply.operation = 'MULTIPLY'
    multiply.inputs[1].default_value = WOOD_RGB_MULTIPLIER
    wood.node_tree.links.new(tex.outputs['Color'], multiply.inputs[0])
    wood.node_tree.links.new(multiply.outputs[0], shader.inputs['Base Color'])

    # The cord is deliberately NOT team-coloured: its material has no team mask contribution.
    cord = bpy.data.materials.new('Ranger bowstring (non-team)')
    cord.use_nodes = True
    texture = cord.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = bpy.data.images.new('Bowstring opaque nonteam source', 1, 1)
    texture.image.pixels[:] = STRING_LINEAR_RGBA
    texture.image.alpha_mode = 'CHANNEL_PACKED'
    texture.image.pack()
    cord.node_tree.links.new(texture.outputs['Color'],
                             cord.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    cord.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = .85
    bow.data.materials.append(cord)
    for p in bow.data.polygons:
        p.use_smooth = True
        p.material_index = 0 if p.index < old_face_count else 1

    state = {'poses': 0, 'maxBendDegrees': 0.0, 'maxStringError': 0.0, 'attachedPoses': 0}

    @persistent
    def update_bow(s, depsgraph=None):
        b = bpy.data.objects.get('RangerBow')
        r = bpy.data.objects.get('RangerRig')
        a = bpy.data.objects.get('RangerArrow')
        if not b or not r or not a or len(b.data.vertices) != FLEXED_VERTEX_COUNT:
            return
        graph = depsgraph or bpy.context.evaluated_depsgraph_get()
        nock = restcenter.copy()
        attached = False
        angle, error = 0.0, 0.0

        # Decide from GEOMETRY, not from a clip name and a timestamp.
        #
        # The preview gated this on `action endswith 'shoot_bow_01' and seconds >= 1.1`, tuned to
        # the preview's own sampling. Against the production clips that gate is wrong: draw_native
        # samples 0.25-1.533s so five of its eight poses fell below 1.1 and rendered unbent, and
        # volley_pullback_01 / volley_release_01 matched no name at all, so every volley pose - a
        # fully drawn bow - had no flex whatever. The user spotted it in the first preview.
        #
        # The bow is drawn exactly when the arrow is present and its nock sits far enough behind
        # the string's rest line for a real solution to exist. If the solver cannot reach the nock
        # within the limb's travel, the arrow is not nocked (stowed, in flight, or a melee pose)
        # and the bow stays at rest. That is self-correcting for any clip, present or future.
        arrow_present = not a.hide_render
        if arrow_present:
            B = b.evaluated_get(graph).matrix_world
            A = a.evaluated_get(graph).matrix_world
            candidate = np.array(B.inverted() @ A @ NOCK_LOCAL)
            draw_distance = float(np.linalg.norm(candidate - restcenter))
            if MIN_DRAW < draw_distance < MAX_DRAW:
                def length(a_):
                    _, tips = geometry(a_)
                    return np.linalg.norm(tips[0] - candidate) + np.linalg.norm(tips[1] - candidate)
                lo, hi = 0.0, math.radians(MAX_BEND_DEGREES)
                for _ in range(28):
                    mid = (lo + hi) / 2
                    if length(mid) > restlength:
                        lo = mid
                    else:
                        hi = mid
                solved = (lo + hi) / 2
                residual = length(solved) - restlength
                # A real nock gives a cord that still measures its rest length. A large residual
                # means the limbs hit their travel limit reaching for something that is not nocked.
                if abs(residual) <= STRING_TOLERANCE:
                    nock, angle, error, attached = candidate, solved, residual, True
        coords, tips = geometry(angle)
        for i, p in enumerate(coords):
            b.data.vertices[i].co = p
        for segment, (start, end) in enumerate(((tips[0], nock), (nock, tips[1]))):
            axis = Vector(end - start).normalized()
            side = axis.cross(Vector((0, 1, 0))).normalized()
            other = axis.cross(side).normalized()
            for ring, center in enumerate((start, end)):
                for j in range(6):
                    theta = 2 * math.pi * j / 6
                    b.data.vertices[ORIGINAL_VERTEX_COUNT + segment * 12 + ring * 6 + j].co = \
                        Vector(center) + STRING_RADIUS * (math.cos(theta) * side + math.sin(theta) * other)
        b.data.update()
        state['poses'] += 1
        state['lastBendDegrees'] = math.degrees(angle)
        state['lastAttached'] = attached
        state['maxBendDegrees'] = max(state['maxBendDegrees'], math.degrees(angle))
        state['maxStringError'] = max(state['maxStringError'], abs(error))
        state['attachedPoses'] += 1 if attached else 0
        # Per-clip drawn counts, so a bake can be checked for silently unbent bow poses
        # instead of the defect only surfacing in a visual preview.
        act = r.animation_data.action.name if r.animation_data and r.animation_data.action else '?'
        per = state.setdefault('byAction', {}).setdefault(act, [0, 0])
        per[0] += 1
        per[1] += 1 if attached else 0

    bpy.app.handlers.frame_change_post.append(update_bow)
    update_bow(scene)
    log(f'bow flex installed: limbLength={limb_length} limbCross={limb_cross} '
        f'restStringLength={restlength:.3f} addedTriangles={len(faces) - old_face_count}')
    return {'limbLengthFactor': limb_length, 'limbCrossSectionFactor': limb_cross,
            'restStringLength': restlength, 'stringRadius': STRING_RADIUS,
            'woodLinearRGBMultiplier': list(WOOD_RGB_MULTIPLIER),
            'addedStringTriangles': len(faces) - old_face_count,
            'addedStringIsNonTeam': True, 'gripVertexIds': grip_ids,
            'nockDefinition': 'Donor shaft-tail center local(.16,0,-19.31); arrow transform untouched.',
            'runtime': state}
