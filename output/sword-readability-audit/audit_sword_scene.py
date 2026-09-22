"""Read-only scene audit: writes measurements, never saves or renders a scene."""
from pathlib import Path
import ctypes,json,math
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
ROOT=Path(__file__).resolve().parents[2]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-sword-actions.blend'))
s=bpy.context.scene;s.render.threads_mode='FIXED';s.render.threads=2
o=bpy.data.objects['RangerSword'];rig=bpy.data.objects['RangerRig']
mesh=o.data
blade=[p for p in mesh.polygons if max(mesh.vertices[i].co.z for i in p.vertices)>100]
vids=sorted({i for p in blade for i in p.vertices})
mat=o.data.materials[0];bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
report={'scene':str(ROOT/'output/ranger-sword-actions.blend'),'savedOrRendered':False,
 'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),'bladePolygons':[p.index for p in blade],
 'bladeVertexIds':vids,'scale':list(o.scale),'constraints':[{'type':c.type,'target':c.target.name,'bone':c.subtarget} for c in o.constraints],
 'material':{'name':mat.name,'nodes':[{'name':n.name,'type':n.type} for n in mat.node_tree.nodes],
 'inputs':{n:bs.inputs[n].default_value for n in ('Metallic','Roughness','IOR','Specular IOR Level')},
 'links':[{'from':l.from_node.name+':'+l.from_socket.name,'to':l.to_node.name+':'+l.to_socket.name} for l in mat.node_tree.links],
 'images':[{'name':n.image.name,'size':list(n.image.size),'colorspace':n.image.colorspace_settings.name,'alphaMode':n.image.alpha_mode,'interpolation':n.interpolation} for n in mat.node_tree.nodes if n.type=='TEX_IMAGE']},
 'blade':[],'poses':[]}
for p in blade:
 angles=[]
 for li in p.loop_indices:
  normal=mesh.corner_normals[li].vector
  angles.append(math.degrees(p.normal.angle(normal)))
 report['blade'].append({'polygon':p.index,'vertices':list(p.vertices),'normal':list(p.normal),'smooth':p.use_smooth,'cornerVsFaceAnglesDegrees':angles})
target=Vector((0,0,120));s.camera.location=target+Vector((0,-600,600*math.tan(math.radians(30))))
s.camera.rotation_euler=(target-s.camera.location).to_track_quat('-Z','Y').to_euler()
s.render.resolution_x=s.render.resolution_y=384;s.render.resolution_percentage=100;s.camera.data.ortho_scale=732
manifest=json.loads((ROOT/'output/ranger-final-frames/frames.json').read_text())
for r in manifest['frames']:
 if r['clip'] not in ('melee_smooth_primary','melee_smooth_alternate') or r['sample'] not in (0,4,8,12,16,23):continue
 action=r.get('sourceClip',r['clip']);action=action if action.startswith('soldier.') else 'soldier.ranger.'+action
 rig.animation_data.action=bpy.data.actions[action];rig.rotation_euler.z=math.pi*r['direction']/4
 frame=1+30*r['seconds'];s.frame_set(int(frame),subframe=frame-int(frame))
 obj=o.evaluated_get(bpy.context.evaluated_depsgraph_get());matrix=obj.matrix_world
 def screen(v):
  q=world_to_camera_view(s,s.camera,matrix@Vector(v));return [q.x*384,(1-q.y)*384]
 def span(a,b):return math.dist(screen(a),screen(b))
 base=(-1.02580,.01763,9.35);tip=(-1.025763,.017637,126.849342)
 report['poses'].append({'key':r['key'],'seconds':r['seconds'],'matrixWorld':[list(row) for row in matrix],
  'bladeProjectedVertices':{str(i):screen(mesh.vertices[i].co) for i in vids},
  'projectedBladeLengthRawPixels':span(base,tip),
  'projectedMidWidthRawPixels':span((-1.0258,-4.0,60),(-1.0258,4.03526,60)),
  'projectedMidThicknessRawPixels':span((-2.86,.01763,60),(.8084,.01763,60)),
  'native64PixelFactor':64/82,'visibleOcclusionMeasured':False})
(Path(__file__).parent/'scene-measurements.json').write_text(json.dumps(report,indent=2))
print('SWORD_AUDIT_DONE',len(report['poses']))
