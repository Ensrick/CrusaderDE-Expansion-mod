"""Headless five-frame leg/sheath triangle and ground-clearance audit."""

import json
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import maa_actions_render as render
import maa_props_setup as props_setup

OUT = ROOT / 'output/shc2-men-at-arms/sheath-narrow-front-full-v60/leg-clearance-audit.json'
manifest = json.loads((OUT.parent / 'manifest.json').read_text(encoding='utf-8'))
model = json.loads(render.MODEL.read_text(encoding='utf-8'))
animation = render.read_animation(render.ANIMATION, prefix='')

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
body, rig = render.setup_body(model, render.TEAM_PREVIEW['red'])
props_setup.remove_native_hip_prop(body)
scene.frame_set(1)
idle = animation['clips']['soldier.man_of_arms.attack_idle_01']
render.sample_pose(rig, model, animation, idle, 0.0)
render.fit_left_arm_to_guard(rig)
props = props_setup.setup_props(rig, source_root=ROOT, team_color=render.TEAM_PREVIEW['red'])
props_setup.set_loadout(props, 'spear')

sheath = next(obj for obj in props['_roots']['sheath'].children
              if obj.name.startswith('MAA_Sheath_ContinuousLeather'))
leg_faces = {}
for side in ('L', 'R'):
    names = {f'Bip01 {side} {part}' for part in ('Thigh', 'Calf', 'Foot')}
    groups = {group.index for group in body.vertex_groups if group.name in names}
    if len(groups) != len(names):
        raise RuntimeError(f'Missing {side} leg skin groups')
    vertices = {vertex.index for vertex in body.data.vertices
                if sum(group.weight for group in vertex.groups if group.group in groups) >= 0.5}
    leg_faces[side] = [tuple(poly.vertices) for poly in body.data.polygons
                       if len(poly.vertices) == 3 and
                       any(index in vertices for index in poly.vertices)]
    if not leg_faces[side]:
        raise RuntimeError(f'No {side} leg triangles')

sheath_triangles = []
for poly in sheath.data.polygons:
    indices = list(poly.vertices)
    sheath_triangles.extend((indices[0], indices[j], indices[j + 1])
                            for j in range(1, len(indices) - 1))
if not sheath_triangles:
    raise RuntimeError('No continuous sheath triangles')

records = []
for action in manifest['actions']:
    name = action['name']
    clip = animation['clips']['soldier.man_of_arms.walk_01' if name == 'walk'
                              else 'soldier.man_of_arms.attack_idle_01']
    for index, frame in enumerate(action['frames']):
        scene.frame_set(index + 1)
        render.sample_pose(rig, model, animation, clip, frame['sourceSeconds'])
        render.fit_left_arm_to_guard(rig, render.GUARD_WALK_NATIVE_SWING
                                     if name == 'walk' else 0.0)
        props_setup.update_props(props, rig)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = body.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            if len(mesh.vertices) != len(body.data.vertices):
                raise RuntimeError('Body topology changed during leg audit')
            leg_points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
        finally:
            evaluated.to_mesh_clear()
        sheath_points = [sheath.matrix_world @ vertex.co for vertex in sheath.data.vertices]
        sheath_tree = BVHTree.FromPolygons(sheath_points, sheath_triangles,
                                          all_triangles=True)
        side_results = {}
        for side in ('L', 'R'):
            leg_tree = BVHTree.FromPolygons(leg_points, leg_faces[side],
                                            all_triangles=True)
            overlaps = leg_tree.overlap(sheath_tree)
            overlap_z = [sum(sheath_points[i].z for i in sheath_triangles[sheath_index]) / 3
                         for _leg_index, sheath_index in overlaps]
            leg_used = {vertex for tri in leg_faces[side] for vertex in tri}
            sheath_used = {vertex for tri in sheath_triangles for vertex in tri}
            distances = [sheath_tree.find_nearest(leg_points[i])[3] for i in leg_used]
            distances.extend(leg_tree.find_nearest(sheath_points[i])[3]
                             for i in sheath_used)
            if any(distance is None for distance in distances):
                raise RuntimeError('Empty leg/sheath nearest result')
            side_results[side] = {'legTriangleCount': len(leg_faces[side]),
                                  'sheathTriangleCount': len(sheath_triangles),
                                  'triangleOverlapCount': len(overlaps),
                                  'overlapSheathCentroidZRange':
                                      [round(min(overlap_z), 3), round(max(overlap_z), 3)]
                                      if overlap_z else None,
                                  'overlapCountsBelowZ':
                                      {str(z): sum(value < z for value in overlap_z)
                                       for z in (60, 75, 90, 105, 120)},
                                  'minimumSampledVertexDistanceUnits':
                                      round(0.0 if overlaps else min(distances), 4)}
        records.append({'action': name, 'seconds': frame['seconds'],
                        'sheathLowestWorldZ': round(min(p.z for p in sheath_points), 4),
                        'legs': side_results})

OUT.write_text(json.dumps({'purpose': 'offline sheathed sword leg and ground audit',
                           'frameCount': len(records), 'frames': records}, indent=2),
               encoding='utf-8')
print('SHEATH_LEG_AUDIT', OUT)

