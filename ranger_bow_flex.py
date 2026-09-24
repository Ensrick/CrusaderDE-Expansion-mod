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
# ART-01c. 0.5.0 shipped 1.32/1.45/1.20 and the author still reads the bow as "very dark" against
# the body at sprite scale. Lifted again, keeping the same warm-neutral ratio (green highest so the
# wood does not go red, blue lowest so it does not go grey).
WOOD_RGB_MULTIPLIER = (1.92, 2.05, 1.74)
STRING_LINEAR_RGBA = [.57, .49, .36, 1]
# Limb rings, GRIP FIRST on each side (ring 0 at z +-12, ring 4 at the tip, z +-90.7). Ring 0 never moves.
RINGS = ([[16, 17, 18, 19], [12, 13, 14, 15], [8, 9, 10, 11], [4, 5, 6, 7], [0, 1, 2, 3]],
         [[36, 37, 38, 39], [32, 33, 34, 35], [28, 29, 30, 31], [24, 25, 26, 27], [20, 21, 22, 23]])
ORIGINAL_VERTEX_COUNT, FLEXED_VERTEX_COUNT = 54, 78
# Draw-detection bounds, in donor world units against a ~200-unit rest string.
MIN_DRAW = 1.0            # below this the nock is effectively on the rest line: no draw
MAX_DRAW = 120.0          # beyond this the arrow is stowed or in flight, not nocked
# Limb travel limit. This was the real cause of "the bow does not bend enough": at the 40.0 this
# shipped with in 0.5.0 the solver could not reach the deepest draws, and a pose it cannot solve
# is REJECTED by STRING_TOLERANCE and rendered dead flat. So the hardest-drawn frames - the ones
# the eye goes to - were the ones with no bend at all, and the coverage check recorded it plainly
# as "draw_native 5/8 bend, peak 34.9 deg" without anyone reading 3/8 as "three flat frames".
# Measured with the cap lifted, the same poses want 70-80 degrees. A cap must be headroom, never
# a shaping parameter.
MAX_BEND_DEGREES = 95.0
STRING_TOLERANCE = 0.75   # cord must still measure its strung length for a nock to be real
# ART-01a. The cord is SHORTER than the unstrung tip span, so the bow is bent before the archer
# touches it - which is what bracing a real bow means and why a strung bow reads as a curve.
# Two things follow, and both are what the author asked for after 0.5.0:
#   * every frame shows bend, including all the follow-through frames after the loose, instead
#     of the limbs snapping dead straight the instant the arrow leaves;
#   * the same nock position now demands more limb travel, so the draw itself bends harder.
# Lower = more pre-curve. Chosen by measuring limb deflection as a fraction of tip-to-tip span,
# against the 0.5.0 build the author judged too weak (limb 1.12, unbraced: 0.133 at rest):
#
#   limb  brace  braceAngle  peakDraw | strungSpan  restDepth  drawDepth
#   1.12   1.00       0.00     70.55  |     200.2      0.133      0.572   <- 0.5.0, but capped
#   1.30   1.00       0.00     51.57  |     228.5      0.136      0.424      at 40 deg, so the
#   1.30   0.95      13.62     67.00  |     217.1      0.200      0.553      deep draws rendered
#   1.30   0.93      18.07     69.81  |     212.5      0.222      0.581      flat instead
#   1.30   0.90      24.14     74.19  |     205.6      0.254      0.627
#   1.30   0.86      31.44     80.42  |     196.5      0.294      0.701
#
# Note the second row: lengthening the limbs ALONE flattens the draw, because a longer bow takes
# a longer string and the string then reaches the nock with less limb travel. The brace is what
# pays that back. 0.93 keeps the bow visibly longer than 0.5.0 (strung span 212.5 against 200.2,
# unstrung 228.5) while deepening the rest curve by two thirds and the full draw beyond anything
# the capped build could show.
BRACE_FACTOR = 0.93


def install(scene, bow_json_path, limb_length=1.30, limb_cross=1.22, log=print,
            brace_factor=None, grip_cross=1.0, draw_gain=1.0, draw_axis_max_degrees=None,
            wood_gain=1.0, max_draw=None, depth_ratio=1.0):
    """Rebuild the bow and install the flex handler. Returns a provenance dict.

    `brace_factor` overrides BRACE_FACTOR for this install (None keeps the module value, so an
    older bake reproduces exactly). `grip_cross` thickens the grip ring in place about its own
    centre - it never moves the grip - so a thicker limb does not step out of a thinner grip.
    ART-14 (the author's 0.8.x verdict "a bit thin ... thicker"): 1.0 keeps
    every earlier bake byte-identical.

    ART-14 decouples the rest curve from the draw bend, which the physical solver ties together
    (a shorter string both pre-bends the rest AND deepens the draw, so "less bowed at rest, deeper
    at full draw" is impossible with the brace alone):
      * `draw_gain` scales only the bend the DRAW adds on top of the brace:
        shown = brace + draw_gain * (solved - brace), capped at MAX_BEND_DEGREES. The string is
        still drawn tip -> nock -> tip, so it always meets the arrow; the limbs simply bend
        further than an inextensible cord would force, which reads as a heavier draw weight.
      * `draw_axis_max_degrees` only counts a nock as drawn when it sits behind the string along
        the draw axis (bow-local -X) within this cone. Without it the solver "draws" the string
        up to the hand while the arrow is pulled from the back quiver overhead (shoot_bow_01
        0-0.65s bent to 74 degrees, deeper than full draw's 31.5), which a draw gain would then
        exaggerate. None keeps the old purely distance-based gate.
      * `depth_ratio` scales only the limb and grip DEPTH (back-to-belly, bow-local X: the axis the
        limbs bend along and the string/arrow lie in) relative to the cross factor, leaving the
        WIDTH (bow-local Y, the broad face perpendicular to the draw plane) and the along-limb Z
        at the cross factor. A real limb is wider than it is deep. 1.0 keeps the uniform scale
        every earlier bake used; ART-14 revision uses 0.85.
      * `max_draw` lowers MAX_DRAW for this install. The deepest real nocked draw in the donor
        clips is 51 units (shoot_bow_end_01 at 0s); the quiver pull reads 94-127. None keeps 120.
      * `wood_gain` multiplies WOOD_RGB_MULTIPLIER for a brighter stave; the texture is untouched.
    """
    brace = BRACE_FACTOR if brace_factor is None else float(brace_factor)
    limb_scale = np.array([limb_cross * depth_ratio, limb_cross, limb_cross])
    grip_scale = np.array([grip_cross * depth_ratio, grip_cross, grip_cross])
    assert 0.5 < brace <= 1.0, f'brace factor {brace} out of range'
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
                if grip_cross != 1.0 or depth_ratio != 1.0:
                    result[i] = centers[side][0] + (original[i] - centers[side][0]) * grip_scale
                continue
            sign = 1 if side == 0 else -1
            rotation = np.array(Matrix.Rotation(-sign * angle * j / 4, 3, 'Y'))
            result[i] = newcenters[side][j] + rotation @ ((original[i] - centers[side][j]) * limb_scale)
        return result, np.array([newcenters[0][-1], newcenters[1][-1]])

    # Unstrung span first, then the cord cut shorter than it, then the angle the limbs settle at
    # once that cord is on. Every later solve targets `restlength`, the STRUNG cord length.
    _, unstrungtips = geometry(0)
    unstrung = float(np.linalg.norm(unstrungtips[0] - unstrungtips[1]))
    restlength = unstrung * brace

    def tipspan(a_):
        _, t = geometry(a_)
        return float(np.linalg.norm(t[0] - t[1]))

    lo, hi = 0.0, math.radians(MAX_BEND_DEGREES)
    assert tipspan(hi) < restlength <= unstrung, (
        f'brace factor {brace} needs more than {MAX_BEND_DEGREES} degrees of limb travel')
    for _ in range(40):
        mid = (lo + hi) / 2
        if tipspan(mid) > restlength:
            lo = mid
        else:
            hi = mid
    brace_angle = (lo + hi) / 2
    rest, resttips = geometry(brace_angle)
    restcenter = resttips.mean(0)
    grip_ids = [i for i, (_, j) in membership.items() if j == 0]
    grip_ring_ids = [ids for side in RINGS for ids in [side[0]]]
    if grip_cross == 1.0 and depth_ratio == 1.0:
        assert np.array_equal(rest[grip_ids], original[grip_ids]), 'the grip must not move'
    else:
        # Thickened in place: every grip ring keeps its centre, so the hand still holds the bow
        # at exactly the donor point.
        for ids in grip_ring_ids:
            assert np.allclose(rest[ids].mean(0), original[ids].mean(0), atol=1e-9),                 'a thickened grip must keep its centre'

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
    wood_rgb = tuple(c * wood_gain for c in WOOD_RGB_MULTIPLIER)
    multiply.inputs[1].default_value = wood_rgb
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

    state = {'poses': 0, 'maxBendDegrees': 0.0, 'minBendDegrees': 1e9, 'maxStringError': 0.0,
             'attachedPoses': 0, 'braceDegrees': math.degrees(brace_angle)}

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
        state['lastDrawDistance'] = 0.0
        state['lastDrawAxisDegrees'] = None
        # At rest the bow is BRACED, not straight: the limbs keep their pre-bend on every frame.
        angle, error = brace_angle, 0.0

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
            state['lastDrawDistance'] = draw_distance
            offset = candidate - restcenter
            axis_degrees = math.degrees(math.acos(max(-1.0, min(1.0, -offset[0] / draw_distance))))                 if draw_distance > 1e-9 else 0.0
            state['lastDrawAxisDegrees'] = axis_degrees
            behind = draw_axis_max_degrees is None or axis_degrees <= draw_axis_max_degrees
            if MIN_DRAW < draw_distance < (MAX_DRAW if max_draw is None else max_draw) and behind:
                def length(a_):
                    _, tips = geometry(a_)
                    return np.linalg.norm(tips[0] - candidate) + np.linalg.norm(tips[1] - candidate)
                # The braced angle is the floor: drawing can only ever add bend to it.
                lo, hi = brace_angle, math.radians(MAX_BEND_DEGREES)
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
                    shown = min(brace_angle + draw_gain * (solved - brace_angle),
                                math.radians(MAX_BEND_DEGREES))
                    nock, angle, error, attached = candidate, shown, residual, True
                    state['lastSolvedDegrees'] = math.degrees(solved)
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
        state['minBendDegrees'] = min(state['minBendDegrees'], math.degrees(angle))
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
        f'unstrungSpan={unstrung:.3f} braceFactor={brace} gripCross={grip_cross} '
        f'stringLength={restlength:.3f} braceAngle={math.degrees(brace_angle):.2f}deg '
        f'addedTriangles={len(faces) - old_face_count}')
    return {'limbLengthFactor': limb_length, 'limbCrossSectionFactor': limb_cross,
            'unstrungTipSpan': unstrung, 'braceFactor': brace, 'gripCrossSectionFactor': grip_cross,
            'depthRatio': depth_ratio,
            'limbSectionScale': {'depthX': float(limb_scale[0]), 'widthY': float(limb_scale[1])},
            'strungTipSpan': float(np.linalg.norm(resttips[0] - resttips[1])),
            'braceAngleDegrees': math.degrees(brace_angle), 'maxBendDegrees': MAX_BEND_DEGREES,
            'restStringLength': restlength, 'stringRadius': STRING_RADIUS,
            'woodLinearRGBMultiplier': list(wood_rgb),
            'drawGain': draw_gain, 'drawAxisMaxDegrees': draw_axis_max_degrees,
            'maxDraw': MAX_DRAW if max_draw is None else max_draw,
            'addedStringTriangles': len(faces) - old_face_count,
            'addedStringIsNonTeam': True, 'gripVertexIds': grip_ids,
            'nockDefinition': 'Donor shaft-tail center local(.16,0,-19.31); arrow transform untouched.',
            'runtime': state}
