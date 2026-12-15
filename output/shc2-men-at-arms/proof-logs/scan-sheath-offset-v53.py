"""Headless scan of sheath hip X and outward lower-tip cant against leg mesh."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import maa_actions_render as render
import maa_props_setup as props_setup

OUT = ROOT / 'output/shc2-men-at-arms/proof-logs/sheath-offset-scan-v54.json'
manifest = json.loads((ROOT / 'output/shc2-men-at-arms/sheath-plus10-guard-v50/manifest.json').read_text())
model = json.loads(render.MODEL.read_text(encoding='utf-8'))
animation = render.read_animation(render.ANIMATION, prefix='')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
body, rig = render.setup_body(model, render.TEAM_PREVIEW['red'])
props_setup.remove_native_hip_prop(body)
scene.frame_set(1)
idle = animation['clips']['soldier.man_of_arms.attack_idle_01']
walk = animation['clips']['soldier.man_of_arms.walk_01']
render.sample_pose(rig, model, animation, idle, 0.0)
render.fit_left_arm_to_guard(rig)
props = props_setup.setup_props(rig, source_root=ROOT, team_color=render.TEAM_PREVIEW['red'])
bind_pelvis_inverse = props_setup._socket(rig, 'Bip01 Pelvis').inverted()
sheath = next(obj for obj in props['_roots']['sheath'].children
              if obj.name.startswith('MAA_Sheath_ContinuousLeather'))
local_sheath_points = [vertex.co.copy() for vertex in sheath.data.vertices]
triangles = []
for poly in sheath.data.polygons:
    vertices = list(poly.vertices)
    triangles.extend((vertices[0], vertices[j], vertices[j+1])
                     for j in range(1,len(vertices)-1))

leg_faces = {}
for side in ('L','R'):
    names = {f'Bip01 {side} {part}' for part in ('Thigh','Calf','Foot')}
    groups = {group.index for group in body.vertex_groups if group.name in names}
    selected = {vertex.index for vertex in body.data.vertices
                if sum(g.weight for g in vertex.groups if g.group in groups)>=0.5}
    leg_faces[side] = [tuple(poly.vertices) for poly in body.data.polygons
                       if len(poly.vertices)==3 and any(i in selected for i in poly.vertices)]

samples = [(action['name'],frame['sourceSeconds'])
           for action in manifest['actions'] for frame in action['frames']]
frame_inputs = []
for index,(action,seconds) in enumerate(samples):
    scene.frame_set(index+1)
    render.sample_pose(rig,model,animation,idle if action=='idle' else walk,seconds)
    render.fit_left_arm_to_guard(rig,render.GUARD_WALK_NATIVE_SWING if action=='walk' else 0.0)
    depsgraph=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(depsgraph)
    mesh=evaluated.to_mesh()
    try:
        leg_points=[evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()
    frame_inputs.append({'action':action,'seconds':seconds,
                         'pelvis':props_setup._socket(rig,'Bip01 Pelvis').copy(),
                         'legTrees':{side:BVHTree.FromPolygons(leg_points,leg_faces[side],all_triangles=True)
                                     for side in ('L','R')}})

rows=[]
for hip_x in (27.0,28.0,29.0,30.0):
    for outward_angle in (0.0,5.0,10.0):
        bind_world=(Matrix.Translation(Vector((hip_x,4.0,props_setup.SHEATH_TOP_Z)))
                    @ Matrix.Rotation(math.radians(props_setup.SHEATH_BACKWARD_ANGLE_DEGREES),4,'X')
                    @ Matrix.Rotation(math.radians(-outward_angle),4,'Y'))
        offset=bind_pelvis_inverse @ bind_world
        frames=[]
        for frame in frame_inputs:
            world=frame['pelvis'] @ offset
            points=[world @ vertex for vertex in local_sheath_points]
            tree=BVHTree.FromPolygons(points,triangles,all_triangles=True)
            side_counts={}
            for side in ('L','R'):
                overlaps=frame['legTrees'][side].overlap(tree)
                centroids=[sum(points[i].z for i in triangles[j])/3 for _leg,j in overlaps]
                side_counts[side]={'all':len(overlaps),
                                   'below90':sum(z<90 for z in centroids),
                                   'below75':sum(z<75 for z in centroids)}
            frames.append({'action':frame['action'],'seconds':round(frame['seconds'],6),
                           'lowestSheathZ':round(min(p.z for p in points),3),
                           'legs':side_counts})
        rows.append({'hipX':hip_x,'outwardAngleDegrees':outward_angle,
                     'totalLeftOverlaps':sum(f['legs']['L']['all'] for f in frames),
                     'totalLeftBelow90':sum(f['legs']['L']['below90'] for f in frames),
                     'totalLeftBelow75':sum(f['legs']['L']['below75'] for f in frames),
                     'frames':frames})

OUT.write_text(json.dumps({'samples':samples,'candidates':rows},indent=2),encoding='utf-8')
print('SHEATH_OFFSET_SCAN',OUT)
