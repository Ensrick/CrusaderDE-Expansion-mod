"""Production step: enlarge the Ranger's hip sheath/scabbard (ART-02).

The user asked for the actual hip sheath to be "a little larger and thicker". Component 10 of
the donor body is that sheath: 11 vertices, 12 triangles, weighted entirely to `Bip01 Pelvis`.
(Component 9 is the BACK QUIVER and is a different item - enlarging it does not satisfy this
request, which is why the earlier optional-quiver preview was recorded as not fulfilling it.)

Derived from the reviewed preview in `prototype_ranger_bow.py --candidate sheath`, which was
preview-only and never connected to the production render path.

The scabbard is scaled about its mouth, along its own axis: modestly longer, more noticeably
thicker, so it reads as a sturdier scabbard rather than a longer one. Only those 11 vertices
move; every other body vertex is asserted unchanged, so the character silhouette, the UVs and
the rig are untouched.
"""
import json
import numpy as np
import bpy

SHEATH_COMPONENT = 10
EXPECTED_WEIGHTS = {'Bip01 Pelvis': 11.0}
# Mouth ring and the reference vertex defining the scabbard's axis, from the donor inspection.
MOUTH_VERTEX_IDS = [25, 26, 28, 30]
AXIS_ROOT_VERTEX = 23


def install(inspection_path, length_factor=1.06, cross_factor=1.12, log=print):
    """Enlarge the sheath in place. Returns a provenance dict."""
    body = bpy.data.objects.get('Ranger')
    if body is None:
        raise RuntimeError('Ranger body object not found.')
    inspection = json.loads(open(inspection_path, encoding='utf8').read())
    component = inspection['components'][SHEATH_COMPONENT]
    if component['weights'] != EXPECTED_WEIGHTS:
        raise RuntimeError(f'Component {SHEATH_COMPONENT} is not the Pelvis-weighted hip sheath: '
                           f'{component["weights"]}')
    ids = component['vertices']

    before = np.array([v.co[:] for v in body.data.vertices])
    mouth = before[MOUTH_VERTEX_IDS].mean(0)
    axis = mouth - before[AXIS_ROOT_VERTEX]
    axis = axis / np.linalg.norm(axis)

    for i in ids:
        offset = before[i] - mouth
        along = axis * np.dot(offset, axis)
        body.data.vertices[i].co = mouth + along * length_factor + (offset - along) * cross_factor
    body.data.update()

    after = np.array([v.co[:] for v in body.data.vertices])
    untouched = sorted(set(range(len(before))) - set(ids))
    if not np.array_equal(after[untouched], before[untouched]):
        raise RuntimeError('Sheath edit moved vertices outside component 10.')

    log(f'sheath enlarged: {len(ids)} vertices, length x{length_factor}, cross-section x{cross_factor}')
    return {'part': 'Hip sheath/scabbard (component 10, Pelvis-weighted)',
            'componentVertexIds': ids, 'attachmentAnchor': mouth.tolist(),
            'lengthFactor': length_factor, 'crossSectionFactor': cross_factor,
            'bodyVerticesMoved': len(ids), 'otherBodyVerticesUnchanged': True}
