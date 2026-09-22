"""Run with Blender --background --python; imports the recovered bind-pose asset.

No camera/light is installed: DE calibration is still pending.
"""
from pathlib import Path
import json
import bpy
from mathutils import Matrix, Quaternion, Vector

root = Path(__file__).resolve().parent
data = json.loads((root / 'output/ranger-model.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('RangerMesh')
indices = data['indices']
mesh.from_pydata(data['positions'], [], [indices[i:i+3] for i in range(0,len(indices),3)])
mesh.update()
obj = bpy.data.objects.new('Ranger',mesh)
bpy.context.collection.objects.link(obj)
uv = mesh.uv_layers.new(name='UVMap')
for loop in mesh.loops:
    u,v = data['uv'][loop.vertex_index]
    uv.data[loop.index].uv = (u,1-v)
for polygon in mesh.polygons:
    polygon.use_smooth = True

mat = bpy.data.materials.new('Ranger source diffuse')
mat.use_nodes = True
tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(str(root/'source-assets/textures/characters/ranger/ranger.colour.dds'))
tex.image.pack()
shader = mat.node_tree.nodes.get('Principled BSDF')
mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
shader.inputs['Roughness'].default_value = 0.8
obj.data.materials.append(mat)

arm = bpy.data.armatures.new('RangerSkeleton')
rig = bpy.data.objects.new('RangerRig',arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
world = []
for name,parent,inv_t,inv_q,t,q in data['bones']:
    # Vision stores the opposite quaternion rotation convention to Blender.
    # Conjugation is required: accumulated bind * supplied inverse bind = I.
    local = Matrix.Translation(Vector(t)) @ Quaternion((q[3],q[0],q[1],q[2])).conjugated().to_matrix().to_4x4()
    transform = local if parent == -1 else world[parent] @ local
    world.append(transform)
    bone = arm.edit_bones.new(name)
    bone.head = transform.translation
    bone.tail = bone.head + transform.to_3x3() @ Vector((0,8,0))
    bone.matrix = transform
    if parent != -1:
        bone.parent = arm.edit_bones[data['bones'][parent][0]]
bpy.ops.object.mode_set(mode='OBJECT')
for name,*_ in data['bones']:
    obj.vertex_groups.new(name=name)
for vertex,weights in enumerate(data['weights']):
    for bone,weight in weights:
        obj.vertex_groups[bone].add([vertex],weight,'REPLACE')
modifier = obj.modifiers.new('Ranger skin','ARMATURE')
modifier.object = rig
obj.parent = rig
rig['status'] = 'Recovered bind pose; animation and DE camera/light calibration pending'
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'output/ranger-source.blend'))
print('RANGER_SCENE_SAVED', len(mesh.vertices), len(mesh.polygons), len(arm.bones))
