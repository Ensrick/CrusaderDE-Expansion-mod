"""Blender background script: add real donor animation and diagnostic renders.

The preview camera/light rig is provisional, not calibrated to Crusader DE.
Run: blender --background --python build_ranger_animations.py
"""
from pathlib import Path
import json
import math
import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-source.blend'))
source = json.loads((ROOT/'output/ranger-model.json').read_text())
animations = json.loads((ROOT/'output/ranger-animations.json').read_text())
rig = bpy.data.objects['RangerRig']
obj = bpy.data.objects['Ranger']
scene = bpy.context.scene
scene.render.fps = 30

def matrix(t, q):
    return Matrix.Translation(Vector(t)) @ Quaternion((q[3], q[0], q[1], q[2])).conjugated().to_matrix().to_4x4()

# The LEKS inverse bind and accumulated local bind must agree numerically.
bind_errors = []
for name, parent, inverse_t, inverse_q, t, q in source['bones']:
    product = rig.data.bones[name].matrix_local @ matrix(inverse_t, inverse_q)
    bind_errors.append(max(abs(product[i][j] - (1 if i == j else 0)) for i in range(4) for j in range(4)))
assert max(bind_errors) < 0.002, bind_errors

source_by_name = {bone[0]: index for index,bone in enumerate(animations['bones'])}
rig.animation_data_create()
actions = {}
for clip_name, clip in animations['clips'].items():
    action = bpy.data.actions.new(clip_name)
    action.use_fake_user = True
    rig.animation_data.action = action
    previous_q = {}
    for pos_key, rot_key in zip(clip['positions'], clip['rotations']):
        frame = 1 + pos_key['time'] * scene.render.fps
        for name, parent, inverse_t, inverse_q, t, q in source['bones']:
            index = source_by_name[name]
            target_local = matrix(pos_key['values'][index], rot_key['values'][index])
            rest_local = matrix(t, q)
            basis = rest_local.inverted() @ target_local
            position, rotation, scale = basis.decompose()
            if name in previous_q and rotation.dot(previous_q[name]) < 0:
                rotation.negate()
            previous_q[name] = rotation.copy()
            pose = rig.pose.bones[name]
            pose.rotation_mode = 'QUATERNION'
            pose.location = position
            pose.rotation_quaternion = rotation
            pose.scale = scale
            pose.keyframe_insert('location', frame=frame, group=name)
            pose.keyframe_insert('rotation_quaternion', frame=frame, group=name)
    # Blender 5 stores animation curves in action layers/channelbags.
    for layer in action.layers:
        for strip in layer.strips:
            for channelbag in strip.channelbags:
                for curve in channelbag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'
    actions[clip_name] = action

# The donor bow is a rigid prop. Prop2 is an inferred attachment pending a
# comparison against the source game; mark it explicitly as provisional.
bow_data = json.loads((ROOT/'output/ranger-bow.json').read_text())
mesh = bpy.data.meshes.new('RangerBowMesh')
idx = bow_data['indices']
mesh.from_pydata(bow_data['positions'], [], [idx[i:i+3] for i in range(0,len(idx),3)])
mesh.update()
bow = bpy.data.objects.new('RangerBow', mesh)
bpy.context.collection.objects.link(bow)
uv = mesh.uv_layers.new(name='UVMap')
for loop in mesh.loops:
    u,v = bow_data['uv'][loop.vertex_index]
    uv.data[loop.index].uv = (u, 1-v)
for polygon in mesh.polygons:
    polygon.use_smooth = True
bow.data.materials.append(obj.data.materials[0])
constraint = bow.constraints.new('COPY_TRANSFORMS')
constraint.target = rig
constraint.subtarget = 'Bip01 Prop2'
bow['attachment_status'] = 'Prop2 inferred; source-game placement comparison pending'

rig['status'] = '15 real Ranger donor actions imported; donor prop attachment and target rendering calibration pending'
rig['max_inverse_bind_error'] = max(bind_errors)
rig.animation_data.action = actions['soldier.ranger.walk_01']
scene.frame_start = 1
scene.frame_end = 33
scene.frame_set(1)

camera_data = bpy.data.cameras.new('PROVISIONAL_PREVIEW_30deg')
camera = bpy.data.objects.new('PROVISIONAL_PREVIEW_30deg', camera_data)
bpy.context.collection.objects.link(camera)
target = Vector((0,0,105))
camera.location = target + Vector((310,-540,360))
camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
camera_data.type = 'ORTHO'
camera_data.ortho_scale = 305
scene.camera = camera
scene['camera_status'] = 'Diagnostic orthographic view only; not matched to Crusader DE'
for name,location,energy,size in [('PreviewKey',(-230,-320,550), 2400000, 300),('PreviewFill',(300,-50,230),750000,350)]:
    light_data = bpy.data.lights.new(name, 'AREA')
    light_data.energy = energy
    light_data.shape = 'DISK'
    light_data.size = size
    light = bpy.data.objects.new(name,light_data)
    bpy.context.collection.objects.link(light)
    light.location = location
    light.rotation_euler = (target-light.location).to_track_quat('-Z','Y').to_euler()
scene.world = bpy.data.worlds.new('PreviewWorld')
scene.world.use_nodes = True
scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value = (0.3,0.3,0.3,1)
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = 0.8
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Standard'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/ranger-animated.blend'))

output = ROOT/'output/animation-preview'
output.mkdir(exist_ok=True)
report = {'bind_pose_max_matrix_error':max(bind_errors), 'actions':len(actions), 'previews':[],
          'limitations':['Camera and light are provisional, not calibrated to DE.',
                         'Bow attachment to Prop2 inferred, not verified in donor game.',
                         'No team mask generated; no sprite atlas installed.']}
for short in ('walk_01', 'shoot_bow_01', 'attack_front_01'):
    clip_name = 'soldier.ranger.'+short
    clip = animations['clips'][clip_name]
    rig.animation_data.action = actions[clip_name]
    for index,fraction in enumerate((0,0.33,0.66)):
        frame = 1 + clip['duration'] * 30 * fraction
        scene.frame_set(int(frame), subframe=frame-int(frame))
        path = output/f'{short}_{index:02d}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        report['previews'].append(str(path.relative_to(ROOT)))
(output/'validation.json').write_text(json.dumps(report,indent=2))
print('RANGER_ANIMATION_VALIDATION',json.dumps(report))
