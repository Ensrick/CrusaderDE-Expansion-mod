"""Render local donor frames with a configurable provisional orthographic rig.

Usage: blender --background --python export_ranger_frames.py -- [options]
Frames remain semantic (clip/direction/sample). pack_ranger_atlas.py requires
an explicit verified mapping before assigning native game frame indices.
"""
from pathlib import Path
import argparse
import json
import math
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--output', default='output/ranger-frames')
parser.add_argument('--scene', type=Path, default=ROOT/'output/ranger-animated.blend')
parser.add_argument('--animations', type=Path, default=ROOT/'output/ranger-animations.json')
parser.add_argument('--elevation', type=float, default=30.0)
parser.add_argument('--size', type=int, default=192)
parser.add_argument('--ortho-scale', type=float, default=366.0)
parser.add_argument('--target-height', type=float, default=120.0)
parser.add_argument('--directions', type=int, default=8)
parser.add_argument('--samples', type=int, default=8)
parser.add_argument('--threads', type=int, default=2, help='Bound background rendering CPU use')
parser.add_argument('--clips', nargs='+', default=['idle_01','walk_01','shoot_bow_01','shoot_bow_end_01','attack_front_01'])
parser.add_argument('--mask', action='store_true')
parser.add_argument('--plan', type=Path, help='Explicit semantic tracks and sample times for native timing alignment')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
out = ROOT/args.output
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(args.scene))
rig = bpy.data.objects['RangerRig']
bow = bpy.data.objects['RangerBow']
arrow = bpy.data.objects.get('RangerArrow')
scene = bpy.context.scene
scene.render.threads_mode = 'FIXED'
scene.render.threads = max(1, min(args.threads, 1024))
scene.render.resolution_x = scene.render.resolution_y = args.size
scene.cycles.samples = 16
target = Vector((0,0,args.target_height))
scene.camera.location = target + Vector((0,-600,600*math.tan(math.radians(args.elevation))))
scene.camera.rotation_euler = (target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.ortho_scale = args.ortho_scale
origin = world_to_camera_view(scene,scene.camera,Vector((0,0,0)))
ground_pivot = [origin.x,origin.y]

original_material = bpy.data.objects['Ranger'].data.materials[0]
mask = original_material.copy()
mask.name = 'CandidateTeamMask_InvertedSourceAlpha'
nodes = mask.node_tree.nodes
links = mask.node_tree.links
nodes.clear()
tex = nodes.new('ShaderNodeTexImage')
tex.image = next(n.image for n in original_material.node_tree.nodes if n.type == 'TEX_IMAGE')
subtract = nodes.new('ShaderNodeMath')
subtract.operation = 'SUBTRACT'
subtract.inputs[0].default_value = 1
links.new(tex.outputs['Alpha'],subtract.inputs[1])
emission = nodes.new('ShaderNodeEmission')
links.new(subtract.outputs[0],emission.inputs['Color'])
output = nodes.new('ShaderNodeOutputMaterial')
links.new(emission.outputs[0],output.inputs['Surface'])
arrow_material = arrow.data.materials[0] if arrow else None
arrow_mask = bpy.data.materials.new('Untinted arrow mask')
arrow_mask.use_nodes = True
nodes = arrow_mask.node_tree.nodes
nodes.clear()
emission = nodes.new('ShaderNodeEmission')
emission.inputs['Color'].default_value = (0,0,0,1)
output = nodes.new('ShaderNodeOutputMaterial')
arrow_mask.node_tree.links.new(emission.outputs[0],output.inputs['Surface'])

animations = json.loads(args.animations.read_text())
frames = []
if args.plan:
    tracks = json.loads(args.plan.read_text())['tracks']
else:
    tracks = []
    for short in args.clips:
        clip = animations['clips']['soldier.ranger.' + short]
        count = 1 if short.startswith('idle') else (2 if short.endswith('end_01') else args.samples)
        loop = short.startswith(('walk','run','idle'))
        tracks.append({'key':short,'sourceClip':short,'samples':[
            {'seconds':(sample/(count if loop else max(1,count-1)))*clip['duration'],
             'arrow':short in ('shoot_bow_01','volley_pullback_01')}
            for sample in range(count)]})
for track in tracks:
    short = track['key']
    name = track['sourceClip'] if track['sourceClip'].startswith('soldier.') else 'soldier.ranger.' + track['sourceClip']
    clip = animations['clips'][name]
    rig.animation_data.action = bpy.data.actions[name]
    count = len(track['samples'])
    for direction in track.get('directions', range(args.directions)):
        rig.rotation_euler.z = 2*math.pi*direction/args.directions
        # Bow copies a bone's world transform; it inherits the same rotation.
        for ordinal, timing in enumerate(track['samples']):
            sample = int(timing.get('sampleIndex', ordinal))
            seconds = float(timing['seconds'])
            if not 0 <= seconds <= clip['duration'] + 0.00001:
                raise ValueError(f'Sample outside clip duration: {short} {seconds}')
            if arrow:
                arrow.hide_render = not timing.get('arrow',False)
                arrow.data.materials[0] = arrow_material
            frame = 1+30*seconds
            scene.frame_set(int(frame),subframe=frame-int(frame))
            stem = f'{short}_d{direction:02d}_f{sample:02d}'
            filename = stem+'.png'
            for obj in (bpy.data.objects['Ranger'],bow):
                obj.data.materials[0] = original_material
            scene.render.filepath = str(out/filename)
            bpy.ops.render.render(write_still=True)
            mask_filename = None
            if args.mask:
                for obj in (bpy.data.objects['Ranger'],bow):
                    obj.data.materials[0] = mask
                if arrow:
                    arrow.data.materials[0] = arrow_mask
                scene.view_settings.view_transform = 'Raw'
                mask_filename = stem+'_m.png'
                scene.render.filepath = str(out/mask_filename)
                bpy.ops.render.render(write_still=True)
                scene.view_settings.view_transform = 'Standard'
            frames.append({'key':stem,'clip':short,'sourceClip':track['sourceClip'],'direction':direction,'azimuth_degrees':360*direction/args.directions,
                'sample':sample,'seconds':seconds,'image':filename,'mask':mask_filename,
                'arrowVisible':bool(arrow and timing.get('arrow',False)),
                'renderSize':args.size,'orthographicScale':args.ortho_scale,
                'ground_pivot':ground_pivot,'pixels_per_unit':64})
    # Write after each clip so completed renders survive an interruption.
    manifest = {'version':1,'provisional':True,'camera':{'elevation_degrees':args.elevation,'orthographic_scale':args.ortho_scale,
        'target_height':args.target_height,
        'azimuth_degrees':0,'resolution':args.size,'ground_pivot':ground_pivot},'directions':args.directions,
        'limitations':['Camera/light uncalibrated to Crusader DE.','Direction-to-native-index mapping must be supplied.',
        'Mask uses inverted donor diffuse alpha; source shader behavior not yet verified.',
        'Bow Prop2 attachment inferred. Melee sword prop incomplete.',
        'Native timing plans explicitly resample the donor clips; do not imply identical source actions.'], 'frames':frames}
    (out/'frames.json').write_text(json.dumps(manifest,indent=2))
print('RANGER_FRAMES_EXPORTED',len(frames),out)
