"""Preview-only recruitment portraits from actual SC2 donor animation.

Blender --background --threads 2 --python this_file -- --render
Bundled Python this_file --finish
Never modifies production scenes, source textures, or installed icons.
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output/ranger-recruitment-portrait-v2'
# Overridable by callers. Defaults reproduce the originally approved portraits exactly; GUI-10
# (scripts/render-ranger-icon-source.py) sets the ART-10 Archer-matched cloth and the current
# production bow/arrow/sheath so the icons match the world sprite.
COLOUR_TEXTURE=ROOT/'output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png'
EXTRA_ARGS=()
CANDIDATES=[
    dict(key='A_ready',seconds=0.0,yaw=-40,description='Attack start / ready'),
    dict(key='B_raised',seconds=0.3,yaw=-45,description='Normal attack / raised sword'),
    dict(key='C_swing',seconds=0.4,yaw=-40,description='Normal attack / swing'),
]
RENDER_SIZE=768

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def render():
    import bpy,ctypes
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
    OUT.mkdir(exist_ok=True)
    protected=[ROOT/'output/ranger-sword-actions.blend',ROOT/'render_ranger_refinement.py',
        ROOT/'ui-research/Assets/ranger-icon.png',ROOT/'output/ranger-recruitment-portrait/ranger-recruitment-portrait-compact-red.png']
    hashes={str(p):digest(p) for p in protected}
    # Reuse exactly the approved material/light setup, stopping before its render
    # loop. The shared renderer file is read only. All output paths are isolated.
    source=(ROOT/'render_ranger_refinement.py').read_text()
    marker='for ordinal,record in enumerate(frames):'
    assert source.count(marker)==1
    oldargs=sys.argv
    sys.argv=['render_ranger_refinement.py','--','--output',str(OUT/'raw'),
        '--lighting','balanced-v6','--sword-profile','readable-v3','--samples','64',
        '--no-denoise','--pixel-filter','.75','--render-threads','2',
        '--colour-texture',str(COLOUR_TEXTURE)]+list(EXTRA_ARGS)
    ns={'__file__':str(ROOT/'render_ranger_refinement.py'),'__name__':'portrait_setup'}
    exec(compile(source.split(marker)[0],str(ROOT/'render_ranger_refinement.py'),'exec'),ns)
    sys.argv=oldargs
    scene=ns['scene'];rig=ns['rig'];body=ns['body'];bow=ns['bow'];sword=ns['sword']
    geometry_candidates=[c for c in CANDIDATES if c.get('refinedWeaponGeometry')]
    if geometry_candidates:
        assert len(geometry_candidates)==len(CANDIDATES), 'Geometry changes must apply uniformly to one output set'
        from ranger_weapon_geometry import apply as apply_weapon_geometry
        weapon_geometry_report=apply_weapon_geometry(bow,body,sword)
    else:
        weapon_geometry_report=None
    scene.render.resolution_x=scene.render.resolution_y=RENDER_SIZE
    scene.camera.data.ortho_scale=420
    for obj in [bow,sword]:obj.hide_render=False
    ns['arrow'].hide_render=True
    rig.animation_data.action=bpy.data.actions['soldier.ranger.attack_front_01']
    report=dict(actualDonorOnly=True,previewOnly=True,AIArtwork=False,sourceClip='soldier.ranger.attack_front_01',
        sourceAnimation='source-assets/animations/characters/soldier_master_02.anim',
        sourceScene=str(protected[0]),sourceHashes=hashes,settings=ns['settings'],
        portraitCamera=dict(defaultElevation=30,elevationPerCandidate=True,orthographicScale=420,renderSize=RENDER_SIZE),
        productionCameraOrAssetsChanged=False,attachmentExplicitInRangerXML=False,frames=[],
        refinedWeaponGeometry=weapon_geometry_report,
        swordPolishPortraitOnly=True if weapon_geometry_report else False)
    handids={side:[v.index for v in body.data.vertices if sum(g.weight for g in v.groups
        if body.vertex_groups[g.group].name=='Bip01 '+side+' Hand')>.75] for side in ('L','R')}
    # The former inferred Prop2 transform puts the grip at the wrist. Derive one
    # fixed palm anchor from the actual closed-hand mesh, with seam duplicates
    # removed. Keep donor prop orientation and all original mesh coordinates.
    # This is a documented portrait-only attachment correction, not a recovered
    # donor-runtime attachment rule.
    import statistics
    local_hand=rig.data.bones['Bip01 L Hand'].matrix_local.inverted()
    local_points={tuple(round(float(c),4) for c in local_hand@body.data.vertices[i].co) for i in handids['L']}
    palm_anchor=Vector([statistics.median(p[axis] for p in local_points) for axis in range(3)])
    grip_vertices=[16,17,18,19,36,37,38,39]
    bow_grip=sum((bow.data.vertices[i].co for i in grip_vertices),Vector())/len(grip_vertices)
    report['portraitOnlyBowAttachment']=dict(method='Translate donor Prop2 orientation to actual hand-mesh median anchor',
        handLocalPalmAnchor=list(palm_anchor),uniqueHandVertices=len(local_points),
        bowGripVertices=grip_vertices,bowLocalGripCenter=list(bow_grip),sourceRuntimeRuleRecovered=False)
    def project(point):
        p=world_to_camera_view(scene,scene.camera,point);return [p.x*RENDER_SIZE,(1-p.y)*RENDER_SIZE]
    face_fill_data=bpy.data.lights.new('Portrait-only face fill','AREA')
    face_fill=bpy.data.objects.new('Portrait-only face fill',face_fill_data)
    scene.collection.objects.link(face_fill)
    face_fill_data.shape='DISK';face_fill_data.size=170
    for candidate in CANDIDATES:
        # Portrait-only camera override. The shared world-sprite renderer and
        # its approved 30-degree camera remain untouched.
        elevation=candidate.get('cameraElevation',30)
        look_target=Vector((0,0,candidate.get('cameraTargetZ',120)))
        scene.camera.location=look_target+Vector((0,-600,600*math.tan(math.radians(elevation))))
        scene.camera.rotation_euler=(look_target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
        rig.rotation_euler.z=math.radians(candidate['yaw'])
        frame=1+candidate['seconds']*30;scene.frame_set(int(frame),subframe=frame-int(frame))
        if candidate.get('portraitHeadPitchDegrees'):
            # Portrait-only pose adjustment after the donor action is evaluated.
            # Candidate 0 remains a byte-identical unmodified donor pose.
            from mathutils import Matrix
            head=rig.pose.bones['Bip01 Head']
            head.matrix=head.matrix@Matrix.Rotation(
                math.radians(candidate['portraitHeadPitchDegrees']),4,'X')
        face_fill_data.energy=candidate.get('portraitFaceFillEnergy',0)
        head_center=rig.matrix_world@rig.pose.bones['Bip01 Head'].head
        face_fill.location=head_center+Vector((0,-250,50))
        face_fill.rotation_euler=(head_center-face_fill.location).to_track_quat('-Z','Y').to_euler()
        for c in bow.constraints:c.mute=False
        bpy.context.view_layer.update()
        donor_bow=bow.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
        target_palm=rig.matrix_world@rig.pose.bones['Bip01 L Hand'].matrix@palm_anchor
        translation=target_palm-(donor_bow@bow_grip)
        corrected_bow=donor_bow.copy();corrected_bow.translation+=translation
        for c in bow.constraints:c.mute=True
        bow.matrix_world=corrected_bow
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get();ev=body.evaluated_get(graph);mesh=ev.to_mesh()
        points=[ev.matrix_world@v.co for v in mesh.vertices]
        details={}
        for side,obj,segment in [('R',sword,[(-1,0,-14),(-1,0,0)]),('L',bow,[(0,0,-10),(0,0,10)])]:
            ids=set(handids[side]);handpoints=[points[i] for i in ids]
            polygons=[list(p.vertices) for p in mesh.polygons if all(i in ids for i in p.vertices)]
            tree=BVHTree.FromPolygons(points,polygons)
            om=obj.evaluated_get(graph).matrix_world
            endpoints=[om@Vector(p) for p in segment]
            samples=[endpoints[0].lerp(endpoints[1],n/100) for n in range(101)]
            distances=[tree.find_nearest(p)[3] for p in samples]
            i=min(range(len(samples)),key=lambda n:distances[n]);near=tree.find_nearest(samples[i])
            handxy=[project(p) for p in handpoints];propxy=[project(om@v.co) for v in obj.data.vertices]
            details[side]=dict(weapon=obj.name,handBone='Bip01 '+side+' Hand',handVertices=len(ids),
                handFaces=len(polygons),gripSegmentLocal=segment,gripSegmentWorld=[list(p) for p in endpoints],
                minGripAxisToHandSurface=distances[i],closestGripWorld=list(samples[i]),
                nearestHandSurfaceWorld=list(near[0]),closestGripScreen=project(samples[i]),
                nearestHandSurfaceScreen=project(near[0]),
                wristWorld=list(rig.matrix_world@rig.pose.bones['Bip01 '+side+' Hand'].head),
                wristScreen=project(rig.matrix_world@rig.pose.bones['Bip01 '+side+' Hand'].head),
                handBounds=[min(p[0] for p in handxy),min(p[1] for p in handxy),max(p[0] for p in handxy),max(p[1] for p in handxy)],
                weaponBounds=[min(p[0] for p in propxy),min(p[1] for p in propxy),max(p[0] for p in propxy),max(p[1] for p in propxy)])
        ev.to_mesh_clear()
        for obj in ns['objects']:ns['assign_materials'](obj,ns['materials'][obj.name])
        scene.view_settings.view_transform='Standard'
        scene.render.filepath=str(OUT/'raw'/(candidate['key']+'.png'));bpy.ops.render.render(write_still=True)
        for obj in ns['objects']:ns['assign_materials'](obj,ns['masks'][obj.name])
        scene.view_settings.view_transform='Raw'
        scene.render.filepath=str(OUT/'raw'/(candidate['key']+'_m.png'));bpy.ops.render.render(write_still=True)
        report['frames'].append(dict(candidate,grips=details,bowTranslationWorld=list(translation),
            portraitFaceFillLocation=list(face_fill.location),
            bowTranslationMagnitude=translation.length,palmAnchorWorld=list(target_palm)))
        (OUT/'provenance.json').write_text(json.dumps(report,indent=2))
        print('PORTRAIT_V2_FRAME',candidate['key'],flush=True)
    assert all(digest(Path(p))==h for p,h in hashes.items())
    report['protectedFilesUnchanged']=True
    (OUT/'provenance.json').write_text(json.dumps(report,indent=2))
    print('PORTRAIT_V2_RENDER_DONE',flush=True)

def finish():
    import numpy as np
    from PIL import Image,ImageDraw,ImageFont,ImageOps
    from ranger_body_finish import finish_body
    report=json.loads((OUT/'provenance.json').read_text())
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
    title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',23)
    sheet=Image.new('RGB',(1350,910),(62,68,61));d=ImageDraw.Draw(sheet)
    d.text((16,10),'Ranger portrait preview: actual donor attack poses',font=title,fill='white')
    d.text((16,42),'Three-quarter views. Fresh renders; no AI-generated artwork. Not installed.',font=font,fill='white')
    for column,record in enumerate(report['frames']):
        key=record['key'];raw=Image.open(OUT/'raw'/(key+'.png')).convert('RGBA')
        mask=np.asarray(Image.open(OUT/'raw'/(key+'_m.png')).convert('RGBA'))
        body=finish_body(raw,midtone_gamma=1,saturation=1.1,sharp_amount=.8)
        assert body.getchannel('A').tobytes()==raw.getchannel('A').tobytes()
        pixels=np.asarray(body).copy();amount=mask[:,:,0,None].astype(float)/255
        pixels[:,:,:3]=np.rint(pixels[:,:,:3]*((1-amount)+amount*np.array([.8,.109,.219]))).clip(0,255).astype('uint8')
        red=Image.fromarray(pixels);bbox=body.getchannel('A').getbbox()
        crop=(max(0,bbox[0]-4),max(0,bbox[1]-4),min(raw.width,bbox[2]+4),min(raw.height,bbox[3]+4))
        body.crop(crop).save(OUT/(key+'-neutral.png'));red.crop(crop).save(OUT/(key+'-red.png'))
        record['alphaCrop']=crop;record['bodyAlphaExact']=True;record['portraitSize']=list(red.crop(crop).size)
        x=column*450;d.text((x+14,81),key.replace('_',' ')+' / '+str(record['seconds'])+'s',font=title,fill='white')
        d.text((x+14,111),'Donor yaw '+str(record['yaw'])+'°; camera '+str(record.get('cameraElevation',30))+'°',font=font,fill='white')
        im=ImageOps.contain(red.crop(crop),(420,470),Image.Resampling.LANCZOS)
        sheet.paste(im,(x+(450-im.width)//2,140),im)
        for h,side in enumerate(('R','L')):
            info=record['grips'][side];g=info['closestGripScreen'];r=37*raw.width/768
            box=(int(g[0]-r),int(g[1]-r),int(g[0]+r),int(g[1]+r))
            detail=red.crop(box).resize((208,208),Image.Resampling.NEAREST)
            sheet.paste(detail,(x+8+h*225,654),detail)
            d.text((x+10+h*225,625),'Right / sword' if side=='R' else 'Left / bow',font=font,fill='white')
        d.text((x+12,877),'Hand details: nearest-neighbour enlargement',font=font,fill='white')
    sheet.save(OUT/'candidate-contact-sheet.png')
    (OUT/'provenance.json').write_text(json.dumps(report,indent=2))
    print('PORTRAIT_V2_FINISH_DONE')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--render',action='store_true');p.add_argument('--finish',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    if args.render:render()
    if args.finish:finish()
