"""Isolated background Blender preview: modest Ranger bow or optional quiver.

No shared script, base scene, final asset or installed file is modified.
Run Blender --background --threads 2 --python prototype_ranger_bow.py -- --candidate bow
Then finish the raw output with the existing finisher, targeting this preview folder.
"""
from pathlib import Path
import argparse,ctypes,hashlib,json,math,runpy,sys
import bpy
import numpy as np
from bpy.app.handlers import persistent
from mathutils import Matrix,Vector

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output/ranger-bow-preview'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--candidate',choices=['bow','quiver','sheath'],default='bow')
# ART-01. The first preview used 1.08 for both. The user asked for a LONGER bow, so length
# and cross-section are now independent: lengthening the limbs without fattening them is what
# reads as a longbow. 1.12 is ART-01's revised target; cross-section stays at the reviewed 1.08.
parser.add_argument('--limb-length',type=float,default=1.12,
                    help='limb length multiplier along the limb (grip untouched)')
parser.add_argument('--limb-cross',type=float,default=1.08,
                    help='limb cross-section multiplier; raise only to thicken the stave')
parser.add_argument('--suffix',default='',help='name this candidate so it cannot overwrite another')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
if args.suffix:OUT=OUT.parent/(OUT.name+'-'+args.suffix)
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
OUT.mkdir(exist_ok=True)
source_scene=ROOT/'output/ranger-sword-actions.blend'
source_hash=hashlib.sha256(source_scene.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source_scene))
scene=bpy.context.scene;scene.render.threads_mode='FIXED';scene.render.threads=2
body=bpy.data.objects['Ranger'];bow=bpy.data.objects['RangerBow'];rig=bpy.data.objects['RangerRig']
body_before=np.array([v.co[:] for v in body.data.vertices]);body_uv_before=[tuple(x.uv) for x in body.data.uv_layers.active.data]
bow_source=json.loads((ROOT/'output/ranger-bow.json').read_text());original=np.array(bow_source['positions'])
inspection=json.loads((OUT/'donor-inspection.json').read_text())
report={'candidate':args.candidate,'sourceSceneSHA256':source_hash,'sourceSceneUnmodified':True,
 'cameraAndLighting':'Shared renderer balanced-v6; approved camera30/PPU82/192:366 preserved.',
 'attachment':'Existing inferred Prop2 attachment retained; no hand/arrow transform changes.',
 'bodyVertexChanges':[],'poses':[]}
if args.candidate in ('quiver','sheath'):
 component=9 if args.candidate=='quiver' else 10
 ids=inspection['components'][component]['vertices']
 expected_weights={'Bip01 Spine1':64.0} if component==9 else {'Bip01 Pelvis':11.0}
 assert inspection['components'][component]['weights']==expected_weights
 p=body_before[ids];center=p.mean(0);_,_,basis=np.linalg.svd(p-center,full_matrices=False)
 axis=basis[0];axis*=1 if axis[2]>0 else -1
 mouth=center+axis*np.max((p-center)@axis)
 if args.candidate=='sheath':
  mouth=body_before[[25,26,28,30]].mean(0)
  axis=mouth-body_before[23];axis/=np.linalg.norm(axis)
 for i in ids:
  offset=body_before[i]-mouth;along=axis*np.dot(offset,axis)
  body.data.vertices[i].co=mouth+along*1.06+(offset-along)*1.12
 body.data.update()
 assert np.array_equal(np.array([v.co[:] for v in body.data.vertices])[list(set(range(len(body_before)))-set(ids))],body_before[list(set(range(len(body_before)))-set(ids))])
 report.update(part='Optional back quiver' if component==9 else 'Hip sheath/scabbard: geometry and leather UV identification',
               componentVertexIds=ids,attachmentAnchor=mouth.tolist(),lengthFactor=1.06,crossSectionFactor=1.12,
               optionalQuiverNotSwordSheath=component==9)
 report['bodyVertexChanges']=ids
else:
 # Limb rings preserve the central grip exactly. The original mesh contains no string.
 rings=[[16,17,18,19],[12,13,14,15],[8,9,10,11],[4,5,6,7],[0,1,2,3]],[[36,37,38,39],[32,33,34,35],[28,29,30,31],[24,25,26,27],[20,21,22,23]]
 centers=[[original[ids].mean(0) for ids in side] for side in rings]
 membership={i:(side,j) for side,rs in enumerate(rings) for j,ids in enumerate(rs) for i in ids}
 for i in range(40,54):membership[i]=membership[int(np.argmin(np.linalg.norm(original[:40]-original[i],axis=1)))]
 def geometry(angle):
  result=original.copy();newcenters=[]
  for side,rs in enumerate(rings):
   sign=1 if side==0 else -1;c=[centers[side][0].copy()]
   for j in range(1,5):
    rotation=np.array(Matrix.Rotation(-sign*angle*(j-.5)/4,3,'Y'))
    c.append(c[-1]+rotation@(centers[side][j]-centers[side][j-1])*args.limb_length)
   newcenters.append(c)
  for i,(side,j) in membership.items():
   if j==0:continue
   sign=1 if side==0 else -1
   rotation=np.array(Matrix.Rotation(-sign*angle*j/4,3,'Y'))
   result[i]=newcenters[side][j]+rotation@(original[i]-centers[side][j])*args.limb_cross
  return result,np.array([newcenters[0][-1],newcenters[1][-1]])
 rest,resttips=geometry(0);restcenter=resttips.mean(0);restlength=np.linalg.norm(resttips[0]-resttips[1])
 grip_ids=[i for i,(_,j) in membership.items() if j==0]
 assert np.array_equal(rest[grip_ids],original[grip_ids])
 # Two six-sided cord segments are part of the bow mesh, so the established
 # renderer includes them in beauty, team mask and projected silhouette.
 mesh=bow.data;old_uv=[tuple(x.uv) for x in mesh.uv_layers.active.data]
 faces=[list(p.vertices) for p in mesh.polygons];old_face_count=len(faces)
 newverts=rest.tolist()+[[0,0,0] for _ in range(24)]
 for segment in range(2):
  base=54+segment*12
  for i in range(6):
   j=(i+1)%6;faces.extend([[base+i,base+j,base+6+j],[base+i,base+6+j,base+6+i]])
 mesh.clear_geometry();mesh.from_pydata(newverts,[],faces);mesh.update()
 uv=mesh.uv_layers.new(name='UVMap') if not mesh.uv_layers else mesh.uv_layers.active
 for i,value in enumerate(old_uv):uv.data[i].uv=value
 wood=bow.data.materials[0].copy();wood.name='Preview only lighter woody Ranger bow'
 bow.data.materials.clear();bow.data.materials.append(wood)
 shader=next(n for n in wood.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
 tex=next(n for n in wood.node_tree.nodes if n.type=='TEX_IMAGE')
 multiply=wood.node_tree.nodes.new('ShaderNodeVectorMath');multiply.operation='MULTIPLY'
 multiply.inputs[1].default_value=(1.32,1.45,1.20)
 wood.node_tree.links.new(tex.outputs['Color'],multiply.inputs[0]);wood.node_tree.links.new(multiply.outputs[0],shader.inputs['Base Color'])
 cord=bpy.data.materials.new('Preview only non-team bowstring');cord.use_nodes=True
 texture=cord.node_tree.nodes.new('ShaderNodeTexImage');texture.image=bpy.data.images.new('Bowstring opaque nonteam source',1,1)
 texture.image.pixels[:]=[.57,.49,.36,1];texture.image.alpha_mode='CHANNEL_PACKED';texture.image.pack()
 cord.node_tree.links.new(texture.outputs['Color'],cord.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
 cord.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.85
 bow.data.materials.append(cord)
 for p in bow.data.polygons:p.use_smooth=True;p.material_index=0 if p.index<old_face_count else 1
 report.update(limbLengthFactor=args.limb_length,limbCrossSectionFactor=args.limb_cross,gripVertexIds=grip_ids,
               woodLinearRGBMultiplier=[1.32,1.45,1.20],restStringLength=restlength,
               stringRadius=.8,addedStringTriangles=len(faces)-old_face_count,
               addedStringIsNonTeam=True,nockDefinition='Donor shaft-tail center local(.16,0,-19.31); arrow transform untouched.')
 fullaim=np.array(inspection['poses'][7]['arrowToBow'])@np.array([.16,0,-19.31,1])
 @persistent
 def update_bow(s,depsgraph=None):
  b=bpy.data.objects.get('RangerBow');r=bpy.data.objects.get('RangerRig');a=bpy.data.objects.get('RangerArrow')
  if not b or not r or not a or len(b.data.vertices)!=78:return
  seconds=(s.frame_current+s.frame_subframe-1)/30
  action=r.animation_data.action.name if r.animation_data and r.animation_data.action else ''
  nock=restcenter.copy();attached=False
  graph=depsgraph or bpy.context.evaluated_depsgraph_get()
  if action.endswith('shoot_bow_01') and seconds>=1.1:
   B=b.evaluated_get(graph).matrix_world;A=a.evaluated_get(graph).matrix_world
   nock=np.array(B.inverted()@A@Vector((.16,0,-19.31)));attached=True
  elif action.endswith('shoot_bow_end_01'):
   if seconds<.03-1e-7:
    B=b.evaluated_get(graph).matrix_world;A=a.evaluated_get(graph).matrix_world
    nock=np.array(B.inverted()@A@Vector((.16,0,-19.31)));attached=True
   else:nock=restcenter.copy()
  angle=0.0;error=0.0
  if np.linalg.norm(nock-restcenter)>.001:
   def length(angle):
    _,tips=geometry(angle);return np.linalg.norm(tips[0]-nock)+np.linalg.norm(tips[1]-nock)
   lo,hi=0.0,math.radians(40)
   for _ in range(28):
    mid=(lo+hi)/2
    if length(mid)>restlength:lo=mid
    else:hi=mid
   angle=(lo+hi)/2;error=length(angle)-restlength
  coords,tips=geometry(angle)
  for i,p in enumerate(coords):b.data.vertices[i].co=p
  for segment,(start,end) in enumerate(((tips[0],nock),(nock,tips[1]))):
   axis=Vector(end-start).normalized();side=axis.cross(Vector((0,1,0))).normalized();other=axis.cross(side).normalized()
   for ring,center in enumerate((start,end)):
    for j in range(6):
     theta=2*math.pi*j/6
     b.data.vertices[54+segment*12+ring*6+j].co=Vector(center)+.8*(math.cos(theta)*side+math.sin(theta)*other)
  b.data.update()
  r['bowPrototypeState']=json.dumps(dict(action=action,seconds=seconds,extraTipBendDegrees=math.degrees(angle),
    stringLengthError=error,nockAttachedToArrow=attached,nockLocal=nock.tolist(),tipCenters=tips.tolist()))
  key=(action,round(seconds,6))
  if key not in recorded:
   report['poses'].append(json.loads(r['bowPrototypeState']));recorded.add(key)
 recorded=set()
 bpy.app.handlers.frame_change_post.append(update_bow)
 update_bow(scene)

assert [tuple(x.uv) for x in body.data.uv_layers.active.data]==body_uv_before
if args.candidate=='bow':assert np.array_equal(np.array([v.co[:] for v in body.data.vertices]),body_before)
preview_scene=OUT/(args.candidate+'-prototype.blend')
bpy.ops.wm.save_as_mainfile(filepath=str(preview_scene))
tracks=[]
if args.candidate=='bow':
 duration=json.loads((ROOT/'output/ranger-animations.json').read_text())['clips']['soldier.ranger.shoot_bow_01']['duration']
 tracks=[dict(key='bow_preview_rest',sourceClip='walk_01',directions=[0,3],samples=[dict(seconds=0,arrow=False)]),
  dict(key='bow_preview_draw',sourceClip='shoot_bow_01',directions=[0,3],samples=[dict(seconds=.25+i*(duration-.25)/7,arrow=True) for i in range(8)]),
  dict(key='bow_preview_release',sourceClip='shoot_bow_end_01',directions=[0,3],samples=[dict(seconds=t,arrow=t<.03) for t in [0,.012,.03,.1]])]
else:
 tracks=[dict(key=args.candidate+'_preview_rest',sourceClip='walk_01',directions=[0,3,4,6],samples=[dict(seconds=0,arrow=False)])]
plan=OUT/(args.candidate+'-plan.json');mapping=OUT/(args.candidate+'-mapping.json')
plan.write_text(json.dumps(dict(version=1,provisional=True,tracks=tracks),indent=2))
keys=[f"{t['key']}_d{d:02d}_f{i:02d}" for t in tracks for d in t['directions'] for i in range(len(t['samples']))]
mapping.write_text(json.dumps(dict(frames={f'preview-{i}':key for i,key in enumerate(keys)}),indent=2))
sys.argv=['render_ranger_refinement.py','--','--scene',str(preview_scene),'--mapping',str(mapping),'--extra-plan',str(plan),
 '--output',str(OUT/(args.candidate+'-raw')),'--lighting','balanced-v6','--sword-profile','readable-v3',
 '--colour-texture',str(ROOT/'output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png'),
 '--samples','64','--no-denoise','--pixel-filter','.75','--render-threads','2']
runpy.run_path(str(ROOT/'render_ranger_refinement.py'),run_name='__main__')
assert hashlib.sha256(source_scene.read_bytes()).hexdigest()==source_hash
(OUT/(args.candidate+'-geometry-report.json')).write_text(json.dumps(report,indent=2))
print('RANGER_BOW_PROTOTYPE_DONE',args.candidate)
