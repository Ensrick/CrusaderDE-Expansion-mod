"""Add the real donor sword to a NEW scene; never alter the passing source scene.

SWORD model/texture are declared by donor XML. The Ranger's Prop1 attachment is
inferred from the animation's prop/hand transforms, not explicit Ranger XML.
The bow keeps its existing Prop2 attachment. Only melee renders should show the
sword; no invented back/hip stow transform is added.
"""
from pathlib import Path
import ctypes,json,math,sys
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parent
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-shared-actions.blend'))
assert 'RangerSword' not in bpy.data.objects
data=json.loads((ROOT/'output/ranger-sword.json').read_text())
mesh=bpy.data.meshes.new('RangerSwordMesh')
indices=data['indices'];mesh.from_pydata(data['positions'],[],[indices[i:i+3] for i in range(0,len(indices),3)])
mesh.update()
sword=bpy.data.objects.new('RangerSword',mesh);bpy.context.collection.objects.link(sword)
uv=mesh.uv_layers.new(name='UVMap')
for loop in mesh.loops:
    u,v=data['uv'][loop.vertex_index];uv.data[loop.index].uv=(u,1-v)
for polygon in mesh.polygons:polygon.use_smooth=True
material=bpy.data.materials.new('Actual donor Ranger SWORD material');material.use_nodes=True
tex=material.node_tree.nodes.new('ShaderNodeTexImage')
tex.image=bpy.data.images.load(str(ROOT/'source-assets/textures/characters/crusader_swordsman/crusader_swordsman.colour.dds'))
tex.image.pack()
shader=material.node_tree.nodes.get('Principled BSDF')
material.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
shader.inputs['Roughness'].default_value=0.7
sword.data.materials.append(material)
constraint=sword.constraints.new('COPY_TRANSFORMS');constraint.target=bpy.data.objects['RangerRig'];constraint.subtarget='Bip01 Prop1'
sword['model_source']='definitions/models.xml SWORD -> crusader_lord_sword.high.model'
sword['material_source']='crusader_lord_sword.high.model_data/materials.xml -> crusader_swordsman.colour.dds'
sword['attachment_status']='Prop1 inferred and checked against right-hand animation; Ranger XML does not explicitly declare sword attachment.'
sword['visibility_contract']='Show only in melee/attack-idle/defend. Arrow hidden in melee. Bow remains attached to Prop2; donor bow-stow rule not recovered.'
sword.hide_render=True
scene=bpy.context.scene;scene.render.threads_mode='FIXED';scene.render.threads=2
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/ranger-sword-actions.blend'))

rig=bpy.data.objects['RangerRig'];rig.animation_data.action=bpy.data.actions['soldier.ranger.attack_front_01']
rig.rotation_euler.z=0
report={'vertices':len(mesh.vertices),'triangles':len(mesh.polygons),
        'source_scene':'ranger-shared-actions.blend','new_scene':'ranger-sword-actions.blend',
        'attachment':'Bip01 Prop1','attachment_explicit_in_xml':False,'hand_checks':[]}
for seconds in [0,.2,.4,.6,.8]:
    frame=1+seconds*30;scene.frame_set(int(frame),subframe=frame-int(frame))
    p=rig.matrix_world@rig.pose.bones['Bip01 Prop1'].head
    h=rig.matrix_world@rig.pose.bones['Bip01 R Hand'].head
    l=rig.matrix_world@rig.pose.bones['Bip01 L Hand'].head
    bow=rig.matrix_world@rig.pose.bones['Bip01 Prop2'].head
    report['hand_checks'].append({'seconds':seconds,'sword_prop_to_right_wrist':(p-h).length,
                                 'sword_prop_to_left_wrist':(p-l).length,'bow_prop_to_left_wrist':(bow-l).length})
out=ROOT/'output/ranger-sword-preview';out.mkdir(exist_ok=True)
(out/'validation.json').write_text(json.dumps(report,indent=2))
if '--preview' in sys.argv:
    sword.hide_render=False;bpy.data.objects['RangerArrow'].hide_render=True
    scene.render.resolution_x=scene.render.resolution_y=384
    scene.camera.data.ortho_scale=732
    target=Vector((0,0,120));scene.camera.location=target+Vector((0,-600,600*math.tan(math.radians(30))))
    scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.cycles.samples=16
    for direction in [0,2]:
        rig.rotation_euler.z=math.pi*direction/4
        for phase,seconds in enumerate([0,.2,.4,.6]):
            frame=1+seconds*30;scene.frame_set(int(frame),subframe=frame-int(frame))
            scene.render.filepath=str(out/f'attack_d{direction}_p{phase}.png')
            bpy.ops.render.render(write_still=True)
print('RANGER_SWORD_SCENE',json.dumps(report))
