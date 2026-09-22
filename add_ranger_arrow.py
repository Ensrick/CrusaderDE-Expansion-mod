"""Attach the native donor ARROW prop using its explicit animation XML joint."""
from pathlib import Path
import json
import bpy

ROOT=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-animated.blend'))
if 'RangerArrow' in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects['RangerArrow'],do_unlink=True)
data=json.loads((ROOT/'output/ranger-arrow.json').read_text())
mesh=bpy.data.meshes.new('RangerArrowMesh')
indices=data['indices']
mesh.from_pydata(data['positions'],[],[indices[i:i+3] for i in range(0,len(indices),3)])
mesh.update()
arrow=bpy.data.objects.new('RangerArrow',mesh)
bpy.context.collection.objects.link(arrow)
uv=mesh.uv_layers.new(name='UVMap')
for loop in mesh.loops:
    u,v=data['uv'][loop.vertex_index]
    uv.data[loop.index].uv=(u,1-v)
material=bpy.data.materials.new('Native donor arrow')
material.use_nodes=True
tex=material.node_tree.nodes.new('ShaderNodeTexImage')
tex.image=bpy.data.images.load(str(ROOT/'source-assets/textures/props/weapons.colour.dds'))
tex.image.pack()
shader=material.node_tree.nodes.get('Principled BSDF')
material.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
shader.inputs['Roughness'].default_value=0.8
arrow.data.materials.append(material)
constraint=arrow.constraints.new('COPY_TRANSFORMS')
constraint.target=bpy.data.objects['RangerRig']
constraint.subtarget='Bip01 Prop1'
arrow['attachment_source']='definitions/animations.xml Ranger.Attacks.SHOOTING_01: ARROW -> Bip01 Prop1'
arrow.hide_render=True
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/ranger-animated.blend'))
print('RANGER_ARROW_ATTACHED',len(mesh.vertices),len(mesh.polygons))
