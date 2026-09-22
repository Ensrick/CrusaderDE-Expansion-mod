from pathlib import Path
import ctypes,json,math
import bpy
from mathutils import Vector
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-sword-actions.blend'))
s=bpy.context.scene;s.render.threads_mode='FIXED';s.render.threads=2
bow=bpy.data.objects['RangerBow'];body=bpy.data.objects['Ranger'];arrow=bpy.data.objects['RangerArrow'];rig=bpy.data.objects['RangerRig']
report={'objects':{},'components':[],'poses':[]}
for o in [bow,body,arrow]:
 report['objects'][o.name]={'vertices':len(o.data.vertices),'triangles':len(o.data.polygons),
  'modifiers':[{'type':m.type} for m in o.modifiers],
  'constraints':[{'type':c.type,'bone':c.subtarget if hasattr(c,'subtarget') else None} for c in o.constraints],
  'materials':[m.name for m in o.data.materials]}
# Connected components after welding position duplicates, without modifying mesh.
verts=body.data.vertices;parent=list(range(len(verts)))
def find(i):
 while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
 return i
def union(a,b):parent[find(a)]=find(b)
seen={}
for v in verts:
 key=tuple(round(c,3) for c in v.co)
 if key in seen:union(v.index,seen[key])
 else:seen[key]=v.index
for p in body.data.polygons:
 for i in p.vertices[1:]:union(p.vertices[0],i)
components={}
for v in verts:components.setdefault(find(v.index),[]).append(v.index)
for ids in sorted(components.values(),key=len,reverse=True):
 coords=[verts[i].co for i in ids];weights={}
 for i in ids:
  for g in verts[i].groups:weights[body.vertex_groups[g.group].name]=weights.get(body.vertex_groups[g.group].name,0)+g.weight
 report['components'].append({'vertices':ids,'count':len(ids),'min':[min(c[i] for c in coords) for i in range(3)],
  'max':[max(c[i] for c in coords) for i in range(3)],'weights':weights})
animations=json.loads((ROOT/'output/ranger-animations.json').read_text())['clips']
for clip in ['idle_01','shoot_bow_01','shoot_bow_end_01']:
 name='soldier.ranger.'+clip;rig.animation_data.action=bpy.data.actions[name]
 duration=animations[name]['duration'];times=([0] if clip=='idle_01' else ([0,.25,.45,.65,.85,duration] if clip=='shoot_bow_01' else [0,.03,.065,duration]))
 for seconds in times:
  frame=1+seconds*30;s.frame_set(int(frame),subframe=frame-int(frame));deps=bpy.context.evaluated_depsgraph_get()
  B=bow.evaluated_get(deps).matrix_world;A=arrow.evaluated_get(deps).matrix_world;local=B.inverted()
  bones={name:list(local@(rig.matrix_world@b.head)) for name,b in rig.pose.bones.items() if ('Hand' in name or 'Finger' in name or 'Prop' in name)}
  report['poses'].append({'clip':clip,'seconds':seconds,'duration':duration,'bonesInBowLocal':bones,
   'arrowToBow':[list(row) for row in local@A],
   'arrowVerticesInBowLocal':[list(local@A@v.co) for v in arrow.data.vertices]})
(OUT/'donor-inspection.json').write_text(json.dumps(report,indent=2))
print('BOW_INSPECTION_DONE',len(report['components']),len(report['poses']))
