"""Production arrow: a shaft thick enough to read, and wood light enough to see.

ART-01d. The author's words after 0.5.0: "The arrow he draws looks too small and black; much
the same issue we had and fixed with the sword, and the one we're trying to fix with the bow."

That is the same defect the sword had and the same remedy applies. Measured, not guessed
(`output/ranger-sword-actions.blend`, RangerArrow, 49 vertices / 20 polygons, one material):

  * the shaft is a **three-sided prism** about the centreline (0.150, 0.000), circumradius
    **2.17** donor units, running z -16.86 -> 82.24, with a head to z 106.40;
  * the whole arrow is **132.2 units long**, so the shaft is 3.3% of its own length and about
    2.6% of the bow's 182-unit span. At the atlas's render density that is a one-to-two pixel
    line, which is exactly why it reads as a black hair rather than an arrow;
  * three fletching vanes sit at 120 degrees around the same centreline, verts 9-17 and 40-48.

Every feature is radial about one centreline, so the fix is the sword's fix: scale the cross
section, never the length, about that centreline. The nock the bow's string solver aims at
(local .16, 0, -19.31) sits 0.01 units off the centreline, so it is a fixed point of the scale
to within a hundredth of a unit and `ranger_bow_flex.NOCK_LOCAL` stays valid untouched.

The rig, the arrow's transform, its UVs and its z extent are never modified. Imported inside
Blender only.
"""
import bpy

# Shaft triangle centroid at z=-16.857, from the three donor verts 0/1/2.
CENTERLINE = (0.150, 0.000)
# Polygons 14-19 are the six fletching triangles; their vertices are these and nothing else.
FLETCH_VERTICES = frozenset(range(9, 18)) | frozenset(range(40, 49))
ORIGINAL_VERTEX_COUNT, ORIGINAL_POLYGON_COUNT = 49, 20
# The shaft and head carry the silhouette, so they take the bigger lift; the vanes are already
# the widest part of the arrow and would read as paddles at the same factor.
SHAFT_CROSS_FACTOR = 2.00
FLETCH_CROSS_FACTOR = 1.55
# ART-01c/d. The donor `weapons.colour.dds` region is dark enough that the arrow reads black
# next to the body. Same treatment, and the same warm-neutral ratio, as the bow's wood.
WOOD_RGB_MULTIPLIER = (1.92, 2.05, 1.74)


def install(shaft_factor=SHAFT_CROSS_FACTOR, fletch_factor=FLETCH_CROSS_FACTOR, log=print):
    """Thicken and lighten RangerArrow in place. Returns a provenance dict."""
    arrow = bpy.data.objects.get('RangerArrow')
    if arrow is None:
        raise RuntimeError('RangerArrow not found; the scene is not the Ranger actions scene.')
    mesh = arrow.data
    if len(mesh.vertices) != ORIGINAL_VERTEX_COUNT or len(mesh.polygons) != ORIGINAL_POLYGON_COUNT:
        raise RuntimeError(f'RangerArrow has {len(mesh.vertices)} vertices / {len(mesh.polygons)} '
                           f'polygons, expected {ORIGINAL_VERTEX_COUNT}/{ORIGINAL_POLYGON_COUNT}; '
                           'the arrow is already modified or the donor mesh changed.')
    fletch_from_polygons = {v for p in list(mesh.polygons)[14:] for v in p.vertices}
    assert fletch_from_polygons == set(FLETCH_VERTICES), (
        'the fletching polygons no longer own exactly the recorded vertices; re-measure before scaling')

    x0, y0 = CENTERLINE
    original = [tuple(v.co) for v in mesh.vertices]
    for index, vertex in enumerate(mesh.vertices):
        k = fletch_factor if index in FLETCH_VERTICES else shaft_factor
        vertex.co.x = x0 + (vertex.co.x - x0) * k
        vertex.co.y = y0 + (vertex.co.y - y0) * k
    # The arrow must not get longer, shorter, or move along the shaft: only fatter.
    assert all(v.co.z == original[i][2] for i, v in enumerate(mesh.vertices)), \
        'the arrow changed length; only its cross section may scale'
    mesh.update()

    material = mesh.materials[0].copy()
    material.name = 'Ranger arrow (lightened)'
    mesh.materials.clear()
    mesh.materials.append(material)
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    texture = next(n for n in material.node_tree.nodes if n.type == 'TEX_IMAGE')
    multiply = material.node_tree.nodes.new('ShaderNodeVectorMath')
    multiply.operation = 'MULTIPLY'
    multiply.inputs[1].default_value = WOOD_RGB_MULTIPLIER
    material.node_tree.links.new(texture.outputs['Color'], multiply.inputs[0])
    material.node_tree.links.new(multiply.outputs[0], shader.inputs['Base Color'])
    for polygon in mesh.polygons:
        polygon.material_index = 0

    radius = 2.17 * shaft_factor
    log(f'arrow thickened: shaft x{shaft_factor} (circumradius 2.17 -> {radius:.2f}), '
        f'fletching x{fletch_factor}, wood x{WOOD_RGB_MULTIPLIER}, length unchanged')
    return {'shaftCrossFactor': shaft_factor, 'fletchCrossFactor': fletch_factor,
            'centerline': [x0, y0], 'shaftCircumradius': radius,
            'fletchVertices': sorted(FLETCH_VERTICES),
            'woodLinearRGBMultiplier': list(WOOD_RGB_MULTIPLIER),
            'lengthUnchanged': True, 'nockRemainsValid': True}
