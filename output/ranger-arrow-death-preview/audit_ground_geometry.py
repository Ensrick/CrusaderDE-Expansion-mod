"""Read-only pose/ground inspection for isolated blood-only comparisons."""
from pathlib import Path
import ctypes,json,math
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
bpy.ops.wm.open_mainfile(filepath=str(OUT/'ranger-arrow-death-prototype.blend'))
scene=bpy.context.scene;rig=bpy.data.objects['RangerRig'];body=bpy.data.objects['Ranger']
scene.render.threads_mode='FIXED';scene.render.threads=2
target=Vector((0,0,120));scene.camera.location=target+Vector((0,-600,600*math.tan(math.radians(30))))
scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=scene.render.resolution_y=384;scene.render.resolution_percentage=100;scene.camera.data.ortho_scale=732
source=json.loads((ROOT/'output/ranger-balanced-raw/frames.json').read_text())
frames={r['key']:r for r in source['frames']};rows=[]
def pose(clip,time,direction):
    rig.animation_data.action=bpy.data.actions[clip];rig.rotation_euler.z=math.pi*direction/4
    frame=1+30*time;scene.frame_set(int(frame),subframe=frame-int(frame));bpy.context.view_layer.update()
    bones={n:list(rig.matrix_world@rig.pose.bones[n].head) for n in ('Bip01 Pelvis','Bip01 Spine1','Bip01 Head','Bip01 L Foot','Bip01 R Foot')}
    ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    vertices=[ev.matrix_world@v.co for v in mesh.vertices];ev.to_mesh_clear()
    torso=Vector(bones['Bip01 Head'])-Vector(bones['Bip01 Pelvis'])
    return dict(direction=direction,clip=clip,seconds=time,bones=bones,bodyVertexMinZ=min(v.z for v in vertices),
                bodyVertexMaxZ=max(v.z for v in vertices),torsoAxisElevationDegrees=math.degrees(math.atan2(torso.z,math.hypot(torso.x,torso.y))))

for direction in (0,3):
    clip='soldier.generic.death_arrow_2';duration=2.4666666984558105
    rows.append(pose(clip,duration,direction))
assert all(abs(rows[0][field]-rows[1][field])<1e-4 for field in ('bodyVertexMinZ','bodyVertexMaxZ','torsoAxisElevationDegrees'))
for name in rows[0]['bones']:
    assert abs(rows[0]['bones'][name][2]-rows[1]['bones'][name][2])<1e-4,name

melee=[]
for direction in (0,3):
    final=frames[f'death_native_d{direction:02d}_f23']
    inspection=pose(final['sourceClip'],final['seconds'],direction)
    chest=Vector(inspection['bones']['Bip01 Spine1']);center=Vector((chest.x,chest.y,0))
    # Rotate ellipse axes with the unit; its center was already measured in
    # this facing's world coordinates, so it must not be rotated a second time.
    a=math.pi*direction/4;polygon=[]
    for i in range(48):
        angle=2*math.pi*i/48;radius=1+.09*math.sin(angle*5)+.06*math.cos(angle*7)
        x=43*math.cos(angle)*radius;y=32*math.sin(angle)*radius
        p=center+Vector((x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a),0))
        q=world_to_camera_view(scene,scene.camera,p);polygon.append([q.x*384,(1-q.y)*384])
    origin=world_to_camera_view(scene,scene.camera,Vector((0,0,0)))
    assert all(abs(x-y)<1e-7 for x,y in zip([origin.x,origin.y],final['ground_pivot']))
    melee.append(dict(direction=direction,finalPoseInspection=inspection,groundCenterWorld=list(center),
                      polygonPixels=polygon,sourceFinalKey=final['key'],groundPivotExact=True))
(OUT/'death-ground-geometry.json').write_text(json.dumps(dict(passStatus=True,arrowFinalPoses=rows,
    arrowFinalHeightsInvariantAcrossFacings=True,meleeBloodGroundProjections=melee,productionAssetsChanged=False),indent=2))
print('DEATH_GROUND_INSPECTION_COMPLETE',flush=True)
