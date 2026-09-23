"""Production step: a larger, brighter back quiver and a brighter sheathed sword (ART-13).

The author's words after the 0.8.x Ranger: the sheathed sword (hilt and scabbard) "is a little
too dark", the arrows in the back quiver are "a little too dark", and the back quiver should be
about 15% larger and more visible, still attached to the back and strap with no clipping.

Measured donor parts (`output/ranger-bow-preview/donor-inspection.json`, body `Ranger`):
  * component 9 = the back quiver, 64 vertices, weighted 100% to `Bip01 Spine1`;
  * components 11-13 = the three arrow shafts in it, 14-25 = their twelve fletching pieces, all
    100% `Bip01 Spine1`, so quiver and arrows move as one rigid group with the upper back;
  * component 10 = the hip scabbard (ART-02/07), 100% `Bip01 Pelvis`;
  * `RangerSword`: faces outside the twelve readable-v3 blade faces are the guard and grip.

What this changes, and nothing else:
  * the quiver group is scaled about its own body-facing centre (quiver centroid in X/Z, its
    innermost Y), so the face against the back stays against the back and all growth is outward
    and along the back. `clipping_audit` measures body penetration before and after;
  * the quiver, its arrows, the scabbard and the sword's guard/grip get COPIES of their
    materials with the base colour multiplied (the bow's own `WOOD_RGB_MULTIPLIER` technique). The
    texture files, the rest of the body, the cloth and the team mask source are untouched - the
    copies keep the same image node, so the team-mask pass derives from the same texture alpha.

Imported inside Blender only.
"""
import json
import numpy as np
import bpy

QUIVER_COMPONENT = 9
QUIVER_ARROW_COMPONENTS = tuple(range(11, 26))
SCABBARD_COMPONENT = 10
QUIVER_SCALE = 1.15
# Anchor at the quiver's bottom end and stand it 0.6 donor units (~0.3 px) further off the back.
# Measured by scripts/probe-quiver-clipping.py over every baked clip: about its middle the larger
# quiver pushed into the left arm while running (1.24) and the hood in the death fall (1.93);
# anchored at the mouth it pushed into the drawing arm (3.4). Bottom-anchored with this standoff
# it adds no penetration anywhere the donor quiver had none. The donor quiver's inner face sits
# 7.6 units INSIDE the torso's outer back, so 0.6 keeps it seated on the back and strap.
QUIVER_ANCHOR_ALONG = 0.0
QUIVER_OUTWARD = 0.6
# Linear base-colour multipliers, warm-neutral like the bow wood (green highest, blue lowest) so
# leather and wood lift without going grey or red. Chosen by measured luminance on the review
# frames, recorded in the candidate's review sheet.
QUIVER_RGB = (1.45, 1.50, 1.38)
QUIVER_ARROW_RGB = (1.70, 1.78, 1.60)
SCABBARD_RGB = (1.40, 1.45, 1.34)
HILT_RGB = (1.40, 1.45, 1.34)


def _component_faces(obj, vertex_ids):
    ids = set(vertex_ids)
    return [p.index for p in obj.data.polygons if set(p.vertices) <= ids]


def _brightened(material, rgb, name):
    copy = material.copy()
    copy.name = name
    nodes, links = copy.node_tree.nodes, copy.node_tree.links
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    link = next((l for l in links if l.to_socket == shader.inputs['Base Color']), None)
    if link is None:
        raise RuntimeError(f'{material.name}: base colour is not driven by a node')
    multiply = nodes.new('ShaderNodeVectorMath')
    multiply.operation = 'MULTIPLY'
    multiply.inputs[1].default_value = rgb
    source = link.from_socket
    links.remove(link)
    links.new(source, multiply.inputs[0])
    links.new(multiply.outputs[0], shader.inputs['Base Color'])
    return copy


def _assign(obj, faces, material):
    obj.data.materials.append(material)
    index = len(obj.data.materials) - 1
    for f in faces:
        obj.data.polygons[f].material_index = index
    return index


def install(inspection_path, quiver_scale=QUIVER_SCALE, quiver_rgb=QUIVER_RGB,
            quiver_arrow_rgb=QUIVER_ARROW_RGB, scabbard_rgb=SCABBARD_RGB, hilt_rgb=HILT_RGB,
            blade_faces=(), quiver_outward=QUIVER_OUTWARD, quiver_anchor_along=QUIVER_ANCHOR_ALONG,
            log=print):
    body = bpy.data.objects['Ranger']
    sword = bpy.data.objects.get('RangerSword')
    inspection = json.loads(open(inspection_path, encoding='utf8').read())
    comps = inspection['components']
    quiver_ids = list(comps[QUIVER_COMPONENT]['vertices'])
    arrow_ids = [v for c in QUIVER_ARROW_COMPONENTS for v in comps[c]['vertices']]
    for c in (QUIVER_COMPONENT,) + QUIVER_ARROW_COMPONENTS:
        if set(comps[c]['weights']) != {'Bip01 Spine1'}:
            raise RuntimeError(f'component {c} is not rigid on Bip01 Spine1: {comps[c]["weights"]}')
    group = sorted(set(quiver_ids) | set(arrow_ids))

    before = np.array([v.co[:] for v in body.data.vertices])
    q = before[quiver_ids]
    # Anchor on the quiver's long axis (0 = bottom end, 1 = mouth end), on its body-facing side.
    centre = q.mean(0)
    axis = np.linalg.svd(q - centre, full_matrices=False)[2][0]
    axis = axis if axis[2] > 0 else -axis
    proj = (q - centre) @ axis
    anchor = centre + axis * (proj.min() + (proj.max() - proj.min()) * quiver_anchor_along)
    anchor[1] = q[:, 1].min()
    # +Y is away from the back in the donor rest pose (torso max Y 18.45, quiver 10.84-25.91).
    outward = np.array([0.0, quiver_outward, 0.0])
    for i in group:
        body.data.vertices[i].co = anchor + (before[i] - anchor) * quiver_scale + outward
    body.data.update()
    after = np.array([v.co[:] for v in body.data.vertices])
    rest = sorted(set(range(len(before))) - set(group))
    if not np.array_equal(after[rest], before[rest]):
        raise RuntimeError('quiver scale moved vertices outside the quiver group')

    base = body.data.materials[0]
    quiver_faces = _component_faces(body, quiver_ids)
    arrow_faces = _component_faces(body, arrow_ids)
    scabbard_faces = _component_faces(body, comps[SCABBARD_COMPONENT]['vertices'])
    for faces in (quiver_faces, arrow_faces, scabbard_faces):
        if not faces or any(body.data.polygons[f].material_index != 0 for f in faces):
            raise RuntimeError('unexpected body material layout for a gear part')
    _assign(body, quiver_faces, _brightened(base, quiver_rgb, 'Ranger quiver (brightened)'))
    _assign(body, arrow_faces, _brightened(base, quiver_arrow_rgb, 'Ranger quiver arrows (brightened)'))
    _assign(body, scabbard_faces, _brightened(base, scabbard_rgb, 'Ranger scabbard (brightened)'))
    hilt_faces = []
    if sword is not None:
        blade = set(blade_faces)
        hilt_faces = [p.index for p in sword.data.polygons if p.index not in blade]
        donor = sword.data.materials[0]
        if any(sword.data.polygons[f].material_index != 0 for f in hilt_faces):
            raise RuntimeError('unexpected sword material layout')
        _assign(sword, hilt_faces, _brightened(donor, hilt_rgb, 'Ranger sword hilt (brightened)'))
    log(f'gear readability: quiver+arrows x{quiver_scale} about {np.round(anchor, 2).tolist()} '
        f'({len(group)} verts), faces quiver {len(quiver_faces)} arrows {len(arrow_faces)} '
        f'scabbard {len(scabbard_faces)} hilt {len(hilt_faces)}')
    return {'quiverScale': quiver_scale, 'quiverAnchor': anchor.tolist(), 'quiverOutward': quiver_outward,
            'quiverAnchorAlong': quiver_anchor_along, 'quiverVertexIds': group,
            'quiverRGB': list(quiver_rgb), 'quiverArrowRGB': list(quiver_arrow_rgb),
            'scabbardRGB': list(scabbard_rgb), 'hiltRGB': list(hilt_rgb),
            'faces': {'quiver': len(quiver_faces), 'quiverArrows': len(arrow_faces),
                      'scabbard': len(scabbard_faces), 'hilt': len(hilt_faces)},
            'texturesUnchanged': True, 'otherBodyVerticesUnchanged': True}


def clipping_audit(group_ids, depth=0.5):
    """Count quiver-group vertices that sit inside the rest of the posed body.

    A vertex is 'inside' when its nearest point on the non-quiver body surface is within 8 units
    and the vertex lies more than `depth` behind that surface along its normal. Returns the count
    and the worst depth; compare a scaled and an unscaled scene on the same poses.
    """
    from mathutils.bvhtree import BVHTree
    body = bpy.data.objects['Ranger']
    graph = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(graph)
    mesh = ev.to_mesh()
    world = ev.matrix_world
    verts = [world @ v.co for v in mesh.vertices]
    group = set(group_ids)
    polys = [list(p.vertices) for p in mesh.polygons if not (set(p.vertices) & group)]
    tree = BVHTree.FromPolygons(verts, polys)
    inside, worst = 0, 0.0
    for i in group:
        loc, normal, _, dist = tree.find_nearest(verts[i], 8.0)
        if loc is None:
            continue
        d = (verts[i] - loc).dot(normal)
        if d < -depth:
            inside += 1
            worst = max(worst, -d)
    ev.to_mesh_clear()
    return inside, worst
