"""Add donor Soldier actions to a separate Ranger scene, using rest-relative retargeting.

RANGER explicitly imports Soldier.* in the donor models.xml. All 23 weighted
Ranger bones have matching names and parents in the shared Soldier skeleton.
Their rest lengths differ, so transfer local rest-relative motion rather than
replacing Ranger bone lengths. This is an explicit retargeting approximation.
Run only with Blender --background --python build_ranger_shared_actions.py.
"""
from pathlib import Path
import json
import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-animated.blend'))
mesh = json.loads((ROOT/'output/ranger-model.json').read_text())
animations = json.loads((ROOT/'output/ranger-shared-death-animations.json').read_text())
rig = bpy.data.objects['RangerRig']
source_by_name = {bone[0]: index for index, bone in enumerate(animations['bones'])}

def matrix(t, q):
    return Matrix.Translation(Vector(t)) @ Quaternion((q[3], q[0], q[1], q[2])).conjugated().to_matrix().to_4x4()

for bone in mesh['bones']:
    source = animations['bones'][source_by_name[bone[0]]]
    parent = mesh['bones'][bone[1]][0] if bone[1] >= 0 else None
    source_parent = animations['bones'][source[1]][0] if source[1] >= 0 else None
    assert parent == source_parent, (bone[0], parent, source_parent)

for name, clip in animations['clips'].items():
    assert name not in bpy.data.actions, name
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data.action = action
    previous_q = {}
    for pos, rot in zip(clip['positions'], clip['rotations']):
        frame = 1 + 30 * pos['time']
        for bone in mesh['bones']:
            index = source_by_name[bone[0]]
            source = animations['bones'][index]
            basis = matrix(source[4], source[5]).inverted() @ matrix(pos['values'][index], rot['values'][index])
            location, rotation, scale = basis.decompose()
            if bone[0] in previous_q and rotation.dot(previous_q[bone[0]]) < 0:
                rotation.negate()
            previous_q[bone[0]] = rotation.copy()
            pose = rig.pose.bones[bone[0]]
            pose.rotation_mode = 'QUATERNION'
            pose.location, pose.rotation_quaternion, pose.scale = location, rotation, scale
            pose.keyframe_insert('location', frame=frame, group=bone[0])
            pose.keyframe_insert('rotation_quaternion', frame=frame, group=bone[0])
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'
    action['source'] = animations['source']
    action['retargeting'] = 'Matching-name/parent local rest-relative motion, preserving Ranger bind dimensions; not verified against donor runtime.'

rig['shared_action_status'] = 'Actual Soldier death clip imported; rest-relative retargeting provisional.'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/ranger-shared-actions.blend'))
print('RANGER_SHARED_ACTIONS', list(animations['clips']))
