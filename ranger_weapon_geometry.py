"""Reusable donor-mesh adjustments for Ranger weapon art candidates.

These functions change an in-memory Blender scene. They do not write to the
source .blend, world sprite atlas, or installed game assets. Apply before
capturing material lists for a render, and validate every facing/animation
before using the same parameters in world sprites.
"""

from mathutils import Vector


SHEATH_VERTICES = (22, 23, 24, 25, 26, 27, 28, 29, 30, 41, 42)
BLADE_VERTICES = tuple(range(90, 99)) + tuple(range(161, 172))
BLADE_CENTER = (-1.02580, .01763)
BOW_LIMB_RINGS = (
    ((16, 17, 18, 19), (12, 13, 14, 15), (8, 9, 10, 11),
     (4, 5, 6, 7), (0, 1, 2, 3)),
    ((36, 37, 38, 39), (32, 33, 34, 35), (28, 29, 30, 31),
     (24, 25, 26, 27), (20, 21, 22, 23)),
)


def lengthen_bow(bow, limb_factor=1.12):
    """Lengthen the donor bow outward from both grip rings; preserve the grip."""
    assert len(bow.data.vertices) >= 54
    before = [vertex.co.copy() for vertex in bow.data.vertices]
    membership = {}
    for rings in BOW_LIMB_RINGS:
        centers = [sum((before[i] for i in ring), Vector()) / len(ring)
                   for ring in rings]
        for ordinal, ring in enumerate(rings):
            new_center = centers[0] + (centers[ordinal] - centers[0]) * limb_factor
            for index in ring:
                membership[index] = ordinal
                if ordinal:
                    bow.data.vertices[index].co = new_center + (before[index] - centers[ordinal])
    # The donor's extra vertices belong to the limb surface near a ring.
    for index in range(40, 54):
        closest = min(range(40), key=lambda i: (before[i] - before[index]).length_squared)
        ring_ordinal = membership[closest]
        if ring_ordinal:
            bow.data.vertices[index].co = before[index] + (
                bow.data.vertices[closest].co - before[closest])
    assert all((bow.data.vertices[i].co - before[i]).length < 1e-6
               for ring in (BOW_LIMB_RINGS[0][0], BOW_LIMB_RINGS[1][0]) for i in ring)
    bow.data.update()
    return {'limbFactor': limb_factor, 'gripPreserved': True,
            'changedVertexCount': sum((v.co - before[i]).length > 1e-6
                                      for i, v in enumerate(bow.data.vertices))}


def lengthen_and_clear_sheath(body, length_factor=1.12,
                             cross_section_factor=1.07, outward_at_tip=9.0):
    """Extend only the pelvis-weighted hip scabbard and fan its tip outward.

    The outward offset grows from zero at the mouth so the belt attachment
    stays fixed. Positive donor-local X moves the hanging tip away from the
    Ranger's central leg/apron at the front Barracks view.
    """
    assert len(body.data.vertices) > max(SHEATH_VERTICES)
    before = {index: body.data.vertices[index].co.copy() for index in SHEATH_VERTICES}
    mouth = sum((before[i] for i in (25, 26, 28, 30)), Vector()) / 4
    axis = (mouth - before[23]).normalized()
    distances = [(before[i] - mouth).dot(axis) for i in SHEATH_VERTICES]
    farthest = min(distances)
    assert farthest < -30
    for index in SHEATH_VERTICES:
        offset = before[index] - mouth
        along = axis * offset.dot(axis)
        across = offset - along
        progress = max(0.0, min(1.0, offset.dot(axis) / farthest))
        body.data.vertices[index].co = (mouth + along * length_factor
                                        + across * cross_section_factor
                                        + Vector((outward_at_tip * progress, 0, 0)))
    body.data.update()
    return {'componentVertexIds': list(SHEATH_VERTICES), 'mouth': list(mouth),
            'lengthFactor': length_factor, 'crossSectionFactor': cross_section_factor,
            'outwardAtTip': outward_at_tip, 'mouthAttached': True}


def slim_and_polish_sword(sword, target_width=1.08, target_thickness=1.18,
                          current_width=1.20, current_thickness=1.45,
                          metallic=.28, roughness=.22):
    """Reduce readable-v3 blade bulk, retaining grip/guard and blade length."""
    assert len(sword.data.vertices) > max(BLADE_VERTICES)
    original = [v.co.copy() for v in sword.data.vertices]
    center_x, center_y = BLADE_CENTER
    for index in BLADE_VERTICES:
        vertex = sword.data.vertices[index]
        vertex.co.x = center_x + (vertex.co.x - center_x) * target_width / current_width
        vertex.co.y = center_y + (vertex.co.y - center_y) * target_thickness / current_thickness
    assert all((v.co - original[i]).length < 1e-6
               for i, v in enumerate(sword.data.vertices) if i not in BLADE_VERTICES)
    sword.data.update()
    material = sword.data.materials[-1]
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Specular IOR Level'].default_value = .72
    return {'bladeWidthRelativeToDonor': target_width,
            'bladeThicknessRelativeToDonor': target_thickness,
            'gripGuardAndLengthPreserved': True,
            'metallic': metallic, 'roughness': roughness, 'specularIORLevel': .72}


def apply(bow, body, sword):
    return {'bow': lengthen_bow(bow),
            'sheath': lengthen_and_clear_sheath(body),
            'sword': slim_and_polish_sword(sword)}
