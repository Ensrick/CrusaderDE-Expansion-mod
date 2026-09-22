"""Read-only donor attachment inspection; Blender background, two CPU threads."""
import bpy, ctypes, json, math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-sword-actions.blend'))
scene=bpy.context.scene;scene.render.threads_mode='FIXED';scene.render.threads=2
rig=bpy.data.objects['RangerRig'];body=bpy.data.objects['Ranger']
bow=bpy.data.objects['RangerBow'];sword=bpy.data.objects['RangerSword']
report={'boneNames':[b.name for b in rig.data.bones], 'objects':{}, 'poses':[]}
for obj in (bow,sword):
    report['objects'][obj.name]={'constraints':[{'type':c.type,'target':c.target.name,'bone':c.subtarget,
        'ownerSpace':c.owner_space,'targetSpace':c.target_space} for c in obj.constraints],
        'positions':[list(v.co) for v in obj.data.vertices],
        'dimensions':list(obj.dimensions)}
groups={side:[g.index for g in body.vertex_groups if ('Bip01 '+side+' Hand'==g.name or 'Bip01 '+side+' Finger' in g.name)] for side in ['L','R']}
handids={side:[v.index for v in body.data.vertices if sum(g.weight for g in v.groups if g.group in groups[side])>.75] for side in ['L','R']}
report['handVertexIDs']=handids
report['handRestLocal']={side:[list(rig.data.bones['Bip01 '+side+' Hand'].matrix_local.inverted()@body.data.vertices[i].co) for i in ids] for side,ids in handids.items()}
for clip in ['attack_front_01','attack_front_02','attack_front_03','attack_idle_01']:
    action=bpy.data.actions.get('soldier.ranger.'+clip)
    if action is None:continue
    rig.animation_data.action=action;rig.rotation_euler.z=0
    for seconds in [0,.1,.2,.3,.4,.5,.6,.8]:
        f=1+30*seconds;scene.frame_set(int(f),subframe=f-int(f))
        graph=bpy.context.evaluated_depsgraph_get();ev=body.evaluated_get(graph);mesh=ev.to_mesh()
        hands={side:[ev.matrix_world@mesh.vertices[i].co for i in handids[side]] for side in ['L','R']}
        item={'clip':clip,'seconds':seconds,'hands':{},'props':{}}
        for side in ['L','R']:
            pts=hands[side];center=sum(pts,Vector())/len(pts)
            item['hands'][side]={'center':list(center),'worldVertices':[list(p) for p in pts],
                'wrist':list(rig.matrix_world@rig.pose.bones['Bip01 '+side+' Hand'].head)}
        for obj,side,segment in [(sword,'R',[Vector((-1,0,-16)),Vector((-1,0,0))]),(bow,'L',[Vector((0,0,-6)),Vector((0,0,6))])]:
            eo=obj.evaluated_get(graph);pts=[eo.matrix_world@p for p in segment]
            center=sum(hands[side],Vector())/len(hands[side]);ab=pts[1]-pts[0]
            t=max(0,min(1,(center-pts[0]).dot(ab)/ab.length_squared));closest=pts[0]+t*ab
            item['props'][obj.name]={'matrixWorld':[list(r) for r in eo.matrix_world], 'gripSegment':[list(p) for p in pts],
                'gripToHandCenter':(closest-center).length,'gripToNearestHandVertex':min((p-(pts[0]+max(0,min(1,(p-pts[0]).dot(ab)/ab.length_squared))*ab)).length for p in hands[side])}
        ev.to_mesh_clear();report['poses'].append(item)
(OUT/'grip-inspection.json').write_text(json.dumps(report,indent=2))
print('GRIP_INSPECTION_DONE',len(report['poses']))
