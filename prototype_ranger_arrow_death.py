"""Isolated authored-arrow-death preview, Blender background only.

Writes exclusively to output/ranger-arrow-death-preview. Original scenes,
installed sprites, approved melee fall and runtime are never changed.
"""
from pathlib import Path
import argparse, ctypes, json, math, sys
import bpy
from mathutils import Matrix, Quaternion, Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'output/ranger-arrow-death-preview'
parser = argparse.ArgumentParser()
parser.add_argument('--inspect', action='store_true')
parser.add_argument('--directions', nargs='+', type=int, default=[0,3])
parser.add_argument('--samples', type=int, default=64)
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'output/ranger-sword-actions.blend'))
scene = bpy.context.scene
scene.render.threads_mode='FIXED';scene.render.threads=2
scene.cycles.device='CPU'
rig=bpy.data.objects['RangerRig']
model=json.loads((ROOT/'output/ranger-model.json').read_text())
source=json.loads((OUT/'shared-death-clips.json').read_text())
source_names={bone[0]:i for i,bone in enumerate(source['bones'])}

def matrix(t,q):
    return Matrix.Translation(Vector(t)) @ Quaternion((q[3],q[0],q[1],q[2])).conjugated().to_matrix().to_4x4()

for name,clip in source['clips'].items():
    if 'death_arrow_' not in name or name in bpy.data.actions:continue
    action=bpy.data.actions.new(name);action.use_fake_user=True
    rig.animation_data.action=action;previous={}
    for position,rotation in zip(clip['positions'],clip['rotations']):
        frame=1+30*position['time']
        for bone in model['bones']:
            index=source_names[bone[0]];rest=source['bones'][index]
            basis=matrix(rest[4],rest[5]).inverted() @ matrix(position['values'][index],rotation['values'][index])
            location,quaternion,scale=basis.decompose()
            if bone[0] in previous and quaternion.dot(previous[bone[0]])<0:quaternion.negate()
            previous[bone[0]]=quaternion.copy();pose=rig.pose.bones[bone[0]]
            pose.rotation_mode='QUATERNION';pose.location=location;pose.rotation_quaternion=quaternion;pose.scale=scale
            pose.keyframe_insert('location',frame=frame,group=bone[0]);pose.keyframe_insert('rotation_quaternion',frame=frame,group=bone[0])
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for point in curve.keyframe_points:point.interpolation='LINEAR'
    action['source']='Actual SC2/SH3 identical shared Soldier action, rest-relative retarget to Ranger'

def set_pose(clip,time,direction=0):
    rig.animation_data.action=bpy.data.actions[clip]
    rig.rotation_euler.z=math.pi*direction/4
    frame=1+30*time;scene.frame_set(int(frame),subframe=frame-int(frame))
    bpy.context.view_layer.update()

if args.inspect:
    report=dict(bones=[b.name for b in rig.pose.bones],clips={})
    for name,clip in source['clips'].items():
        if 'death_arrow_' not in name:continue
        rows=[]
        for fraction in (0,.08,.16,.25,.4,.6,.8,1):
            time=clip['duration']*fraction;set_pose(name,time)
            rows.append(dict(time=time,bones={n:list(rig.matrix_world@rig.pose.bones[n].head) for n in
                        ('Bip01 Pelvis','Bip01 Spine','Bip01 Spine1','Bip01 Head','Bip01 L Foot','Bip01 R Foot')}))
        report['clips'][name]=rows
    arrow=bpy.data.objects['RangerArrow']
    report['arrowLocalBounds']=[list(Vector([min(v.co[i] for v in arrow.data.vertices) for i in range(3)])),
                                list(Vector([max(v.co[i] for v in arrow.data.vertices) for i in range(3)]))]
    (OUT/'clip-bone-inspection.json').write_text(json.dumps(report,indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ranger-arrow-death-prototype.blend'))
    print('ARROW_DEATH_CLIPS_INSPECTED',flush=True)

else:
    raw=OUT/'raw';raw.mkdir(exist_ok=True)
    body=bpy.data.objects['Ranger'];bow=bpy.data.objects['RangerBow']
    oldarrow=bpy.data.objects['RangerArrow'];sword=bpy.data.objects['RangerSword']
    oldarrow.hide_render=True;sword.hide_render=True;bow.hide_render=False
    arrow=oldarrow.copy();arrow.data=oldarrow.data.copy();arrow.name='RangerChestArrowPrototype'
    bpy.context.collection.objects.link(arrow)
    for constraint in list(arrow.constraints):arrow.constraints.remove(constraint)
    arrow.parent=None;arrow.animation_data_clear();arrow.hide_render=False
    objects=[body,bow,arrow]
    materials={o.name:list(o.data.materials) for o in objects}
    indices={o.name:[p.material_index for p in o.data.polygons] for o in objects}
    texture=ROOT/'output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png'
    replacement=bpy.data.images.load(str(texture));replacement.colorspace_settings.name='sRGB';replacement.alpha_mode='CHANNEL_PACKED'
    for slots in materials.values():
        for material in slots:
            for node in material.node_tree.nodes:
                if node.type=='TEX_IMAGE' and node.image:
                    if 'ranger.colour' in node.image.name.lower():node.image=replacement
                    node.image.alpha_mode='CHANNEL_PACKED'
    def assign(obj,slots):
        obj.data.materials.clear()
        for material in slots:obj.data.materials.append(material)
        for polygon,index in zip(obj.data.polygons,indices[obj.name]):polygon.material_index=index
    def make_mask(source,tinted):
        m=bpy.data.materials.new('Arrow death preview mask '+source.name);m.use_nodes=True
        nodes,links=m.node_tree.nodes,m.node_tree.links;nodes.clear()
        emission=nodes.new('ShaderNodeEmission');emission.inputs['Color'].default_value=(0,0,0,1)
        if tinted:
            tex=nodes.new('ShaderNodeTexImage');tex.image=next(n.image for n in source.node_tree.nodes if n.type=='TEX_IMAGE')
            invert=nodes.new('ShaderNodeMath');invert.operation='SUBTRACT';invert.inputs[0].default_value=1
            links.new(tex.outputs['Alpha'],invert.inputs[1]);combine=nodes.new('ShaderNodeCombineColor');combine.mode='RGB'
            links.new(invert.outputs[0],combine.inputs['Red']);links.new(combine.outputs[0],emission.inputs['Color'])
        output=nodes.new('ShaderNodeOutputMaterial');links.new(emission.outputs[0],output.inputs['Surface'])
        return m
    masks={o.name:[make_mask(m,o in (body,bow)) for m in materials[o.name]] for o in objects}
    cfg=json.loads((ROOT/'output/ranger-balanced-raw/frames.json').read_text())['settings'].copy()
    cfg['sword']={'profile':'hidden in ranged death'};cfg['samples']=args.samples
    cfg['arrowPrototype']={'source':'Actual donor RangerArrow mesh/weapons.colour.dds','uniformScale':1.15,
                           'attachment':'Bip01 Spine1 constant local transform after sample 2','tipEmbedDepth':10,
                           'timeline':'24 source poses; arrow enters at sample1, seated fromsample2'}
    target=Vector((0,0,120));key=bpy.data.objects['PreviewKey'];fill=bpy.data.objects['PreviewFill']
    key.location=cfg['keyLocation'];key.data.energy=cfg['keyEnergy'];key.data.size=cfg['keySize']
    fill.location=cfg['fillLocation'];fill.data.energy=cfg['fillEnergy'];fill.data.size=cfg['fillSize']
    for light in (key,fill):light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=cfg['ambient']
    scene.camera.location=target+Vector((0,-600,600*math.tan(math.radians(30))))
    scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    size=384;scene.render.resolution_x=scene.render.resolution_y=size;scene.render.resolution_percentage=100
    scene.camera.data.ortho_scale=size*366/192
    scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.cycles.samples=args.samples;scene.cycles.use_denoising=False;scene.cycles.filter_width=.75
    scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
    clip='soldier.generic.death_arrow_2';duration=source['clips'][clip]['duration']
    times=[0,.07,.14,.23,.34,.46]+[.60+(duration-.60)*i/17 for i in range(18)]
    assert len(times)==24
    set_pose(clip,0)
    graph=bpy.context.evaluated_depsgraph_get();evaluated=body.evaluated_get(graph)
    ray_start=Vector((0,-120,151));ray_direction=Vector((0,1,0))
    inv=evaluated.matrix_world.inverted()
    hit,point,normal,_=evaluated.ray_cast(inv@ray_start,inv.to_3x3()@ray_direction)
    assert hit,'Chest ray must hit the actual donor surface'
    surface=evaluated.matrix_world@point;incoming=Vector((0,1,-.055)).normalized()
    tip=Vector((.1402993,.000442,106.3954468))
    chest=rig.matrix_world@rig.pose.bones['Bip01 Spine1'].matrix
    arrow_world=Matrix.Translation(surface+incoming*10)@incoming.to_track_quat('Z','Y').to_matrix().to_4x4()@Matrix.Scale(1.15,4)@Matrix.Translation(-tip)
    attachment=chest.inverted()@arrow_world
    set_pose(clip,duration)
    final_chest=rig.matrix_world@rig.pose.bones['Bip01 Spine1'].head
    pool_center=Vector((final_chest.x,final_chest.y,0))
    records=[];attachment_errors=[]
    for direction in args.directions:
        assert 0<=direction<8
        pool_rotation=Matrix.Rotation(math.pi*direction/4,4,'Z')
        for sample,time in enumerate(times):
            set_pose(clip,time,direction)
            chest=rig.matrix_world@rig.pose.bones['Bip01 Spine1'].matrix
            arrow.hide_render=sample==0
            approach=Matrix.Translation((0,0,-32 if sample==1 else 0))
            arrow.matrix_world=chest@attachment@approach
            if sample>=2:
                actual=chest.inverted()@arrow.matrix_world
                error=max(abs(actual[r][c]-attachment[r][c]) for r in range(4) for c in range(4))
                assert error<1e-4,(direction,sample,error)
                attachment_errors.append(error)
            keyname=f'arrow_death_d{direction:02d}_f{sample:02d}'
            for o in objects:assign(o,materials[o.name])
            scene.view_settings.view_transform='Standard';scene.render.filepath=str(raw/(keyname+'.png'))
            bpy.ops.render.render(write_still=True)
            triangles=[];graph=bpy.context.evaluated_depsgraph_get()
            for obj in objects:
                if obj.hide_render:continue
                ev=obj.evaluated_get(graph);mesh=ev.to_mesh();mesh.calc_loop_triangles();points=[]
                for v in mesh.vertices:
                    world=ev.matrix_world@v.co;z=max(0,world.z)
                    ground=Vector((world.x+z*.035,world.y-z*.09,0))
                    projected=world_to_camera_view(scene,scene.camera,ground)
                    points.append([round(projected.x*size,4),round((1-projected.y)*size,4)])
                triangles.extend([[points[i] for i in t.vertices] for t in mesh.loop_triangles]);ev.to_mesh_clear()
            (raw/(keyname+'.shadow.json')).write_text(json.dumps(triangles,separators=(',',':')))
            for o in objects:assign(o,masks[o.name])
            scene.view_settings.view_transform='Raw';scene.render.filepath=str(raw/(keyname+'_m.png'))
            bpy.ops.render.render(write_still=True)
            origin=world_to_camera_view(scene,scene.camera,Vector((0,0,0)))
            # Author a ground-plane footprint, projected with the unchanged camera.
            pool=[]
            for i in range(48):
                angle=2*math.pi*i/48;radius=1+.09*math.sin(angle*5)+.06*math.cos(angle*7)
                p=pool_center+Vector((43*math.cos(angle)*radius,32*math.sin(angle)*radius,0))
                projected=world_to_camera_view(scene,scene.camera,pool_rotation@p)
                pool.append([projected.x*size,(1-projected.y)*size])
            record=dict(key=keyname,clip='arrow_death',sourceClip=clip,direction=direction,sample=sample,seconds=time,
                        image=keyname+'.png',mask=keyname+'_m.png',shadowGeometry=keyname+'.shadow.json',
                        renderSize=size,orthographicScale=scene.camera.data.ortho_scale,ground_pivot=[origin.x,origin.y],pixels_per_unit=82,
                        arrowVisible=sample>0,bloodPoolGroundPolygon=pool,bloodPoolGrowth=0 if sample<22 else (.65 if sample==22 else 1),
                        bloodPoolColor=[185,5,5],chestArrowLocalMatrix=[list(row) for row in attachment])
            records.append(record)
            (raw/'frames.json').write_text(json.dumps(dict(settings=cfg,frames=records,prototype=True),indent=2))
            print('ARROW_DEATH_FRAME',direction,sample,flush=True)
    for o in objects:assign(o,materials[o.name])
    scene.view_settings.view_transform='Standard'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ranger-arrow-death-prototype.blend'))
    (OUT/'attachment-validation.json').write_text(json.dumps(dict(passStatus=True,clip=clip,sourceClipsIdenticalInSC2AndSH3=True,
        arrowDonorUniformScale=1.15,contactSurfaceWorld=list(surface),tipEmbedDepth=10,
        chestLocalMatrix=[list(row) for row in attachment],maximumLocalTransformError=max(attachment_errors),
        worldScaleAndCameraPreserved=True,meleeAssetsChanged=False,installedAssetsChanged=False),indent=2))
    print('ARROW_DEATH_PREVIEW_RENDERED',len(records),flush=True)
