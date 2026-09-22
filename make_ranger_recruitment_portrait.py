"""Actual approved donor-pose recruitment artwork; never changes the editor icon.

First run in Blender background with --project-in-blender to measure both weapons.
Then run with bundled Python/Pillow to create transparent GUI variants/comparison.
"""
from pathlib import Path
import argparse,hashlib,json,math,sys

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output/ranger-recruitment-portrait'
KEY='melee_smooth_primary_d02_f04'
PALETTE={'neutral':None,'red':(.8,.109,.219),'blue':(.058,.572,.831),'yellow':(1,.823,.137)}


def load(folder):
    manifest=json.loads((folder/'frames.json').read_text())
    record=next(f for f in manifest['frames'] if f['key']==KEY)
    return manifest,record


def project():
    import bpy,ctypes
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
    source=ROOT/'output/ranger-sword-actions.blend';digest=hashlib.sha256(source.read_bytes()).hexdigest()
    manifest,record=load(ROOT/'output/ranger-balanced-frames')
    assert manifest['settings']['sword']['profile']=='readable-v3' and record['swordVisible']
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene=bpy.context.scene;scene.render.threads_mode='FIXED';scene.render.threads=2
    rig=bpy.data.objects['RangerRig'];sword=bpy.data.objects['RangerSword']
    # Exact approved blade geometry; no bow/sheath prototype is loaded.
    ids=manifest['settings']['sword']['bladeVertices']
    for i in ids:
        v=sword.data.vertices[i].co
        v.x=-1.02580+(v.x+1.02580)*1.20;v.y=.01763+(v.y-.01763)*1.45
    sword.data.update()
    name=record['sourceClip'];name=name if name.startswith('soldier.') else 'soldier.ranger.'+name
    rig.animation_data.action=bpy.data.actions[name];rig.rotation_euler.z=math.pi*record['direction']/4
    target=Vector((0,0,120));scene.camera.location=target+Vector((0,-600,600*math.tan(math.radians(30))))
    scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    size=record['renderSize'];scene.render.resolution_x=scene.render.resolution_y=size
    scene.render.resolution_percentage=100;scene.camera.data.ortho_scale=record['orthographicScale']
    frame=1+record['seconds']*30;scene.frame_set(int(frame),subframe=frame-int(frame))
    graph=bpy.context.evaluated_depsgraph_get();bounds={}
    for name in ['RangerBow','RangerSword']:
        obj=bpy.data.objects[name].evaluated_get(graph);mesh=obj.to_mesh();xy=[]
        for v in mesh.vertices:
            p=world_to_camera_view(scene,scene.camera,obj.matrix_world@v.co);xy.append((p.x*size,(1-p.y)*size))
        obj.to_mesh_clear()
        bounds[name]=[min(p[0] for p in xy),min(p[1] for p in xy),max(p[0] for p in xy),max(p[1] for p in xy)]
    OUT.mkdir(exist_ok=True)
    (OUT/'weapon-projection.json').write_text(json.dumps(dict(key=KEY,pose=record,weaponBounds=bounds,
        sourceScene=str(source),sourceSceneSHA256=digest,sceneSaved=False,renderPerformed=False,
        approvedBladeGeometry=True,experimentalBowOrSheath=False),indent=2))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
    print('RANGER_PORTRAIT_WEAPON_PROJECTION',json.dumps(bounds))


def export():
    import numpy as np
    from PIL import Image,ImageDraw,ImageFont,ImageOps
    from ranger_body_finish import finish_body
    OUT.mkdir(exist_ok=True)
    editor=ROOT/'ui-research/Assets/ranger-icon.png';editor_hash=hashlib.sha256(editor.read_bytes()).hexdigest()
    final,record=load(ROOT/'output/ranger-balanced-frames')
    raw_manifest,raw_record=load(ROOT/'output/ranger-balanced-raw')
    assert all(raw_record.get(k)==record.get(k) for k in ['sourceClip','direction','seconds','ground_pivot','renderSize','orthographicScale'])
    assert final['settings']['lighting']=='balanced-v6' and final['settings']['sword']['profile']=='readable-v3'
    assert final['settings']['cameraElevation']==30 and final['settings']['pixelsPerUnit']==82
    geometry=json.loads((OUT/'weapon-projection.json').read_text());assert geometry['key']==KEY
    raw_path=ROOT/'output/ranger-balanced-raw'/raw_record['image']
    raw=Image.open(raw_path).convert('RGBA')
    source_mask=Image.open(ROOT/'output/ranger-balanced-raw'/raw_record['mask']).convert('RGBA')
    finish=final['finishSettings']
    body=finish_body(raw,midtone_gamma=finish['midtoneGamma'],saturation=finish['saturation'],sharp_amount=finish['sharpAmount'])
    assert body.getchannel('A').tobytes()==raw.getchannel('A').tobytes()
    full=body.getchannel('A').getbbox();full=(max(0,full[0]-2),max(0,full[1]-2),min(body.width,full[2]+2),min(body.height,full[3]+2))
    weapon_bottom=max(b[3] for b in geometry['weaponBounds'].values())
    # A knee/waist crop may help future wider cards; always retain both weapons.
    compact_bottom=min(full[3],max(math.ceil(weapon_bottom)+4,round(full[1]+.72*(full[3]-full[1]))))
    compact=(full[0],full[1],full[2],compact_bottom)
    for b in geometry['weaponBounds'].values():
        assert compact[0]<=b[0] and compact[1]<=b[1] and compact[2]>=b[2] and compact[3]>=b[3]
    saved={};array=np.asarray(body)
    for color_name,color in PALETTE.items():
        pixels=array.copy()
        if color:
            r=np.asarray(source_mask)[:,:,0,None].astype(float)/255
            pixels[:,:,:3]=np.rint(pixels[:,:,:3]*((1-r)+r*np.array(color))).clip(0,255).astype('uint8')
        variant=Image.fromarray(pixels)
        suffix='' if color_name=='neutral' else '-'+color_name
        for kind,crop in [('full',full),('compact',compact)]:
            name='ranger-recruitment-portrait'+('' if kind=='full' else '-compact')+suffix+'.png'
            variant.crop(crop).save(OUT/name);saved[kind+'-'+color_name]=name
    # Alpha-trimmed full figure is the main asset; square versions are optional.
    full_image=Image.open(OUT/saved['full-neutral']).convert('RGBA')
    for size in [64,96]:
        fitted=ImageOps.contain(full_image,(size-4,size-4),Image.Resampling.LANCZOS)
        icon=Image.new('RGBA',(size,size));icon.alpha_composite(fitted,((size-fitted.width)//2,(size-fitted.height)//2))
        icon.save(OUT/f'ranger-recruitment-icon-{size}.png')
    card=Image.new('RGBA',(54,38));small=ImageOps.contain(full_image,(54,38),Image.Resampling.LANCZOS)
    card.alpha_composite(small,((54-small.width)//2,(38-small.height)//2));card.save(OUT/'ranger-recruitment-card-54x38.png')
    # Retain source mask-R and exact body alpha for a future dynamic team tint.
    m=np.asarray(source_mask).copy();m[:,:,1:3]=0;m[:,:,3]=np.asarray(body)[:,:,3];m[m[:,:,3]==0]=0
    Image.fromarray(m).crop(full).save(OUT/'ranger-recruitment-portrait-team-mask.png')
    native=ROOT/'output/ui-capacity-review/assets'
    assets=[('Native Archer',native/'archer.png'),('Native Swordsman',native/'swordsman.png'),
            ('Current editor icon',editor),('Ranger / full',OUT/saved['full-red']),('Ranger / compact',OUT/saved['compact-red'])]
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15);title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',21)
    sheet=Image.new('RGB',(1150,600),(70,75,65));d=ImageDraw.Draw(sheet)
    d.text((14,12),'Actual Ranger recruitment artwork / sword and bow drawn',font=title,fill='white')
    d.text((14,43),'Approved donor pose and palette; existing editor icon remains unchanged.',font=font,fill='white')
    native_sizes={}
    for col,(label,path) in enumerate(assets):
        image=Image.open(path).convert('RGBA');native_sizes[label]=list(image.size)
        x=col*230;d.text((x+12,80),label,font=font,fill='white')
        upper=ImageOps.contain(image,(204,250),Image.Resampling.NEAREST)
        sheet.paste(upper,(x+(230-upper.width)//2,108),upper)
        cell=Image.new('RGBA',(54,38));scaled=ImageOps.contain(image,(54,38),Image.Resampling.LANCZOS)
        cell.alpha_composite(scaled,((54-scaled.width)//2,(38-scaled.height)//2))
        sheet.paste(cell,(x+88,373),cell);d.text((x+50,420),'54 x 38 actual slot',font=font,fill='white')
        enlarged=cell.resize((216,152),Image.Resampling.NEAREST)
        sheet.paste(enlarged,(x+7,443),enlarged)
    sheet.save(OUT/'native-recruitment-comparison.png')
    variants=Image.new('RGB',(800,310),(70,75,65));d=ImageDraw.Draw(variants)
    d.text((14,12),'Transparent portrait / native palette variants',font=title,fill='white')
    for col,color_name in enumerate(PALETTE):
        im=Image.open(OUT/saved['full-'+color_name]).convert('RGBA');im=ImageOps.contain(im,(178,235),Image.Resampling.NEAREST)
        variants.paste(im,(col*200+(200-im.width)//2,58),im);d.text((col*200+15,35),color_name,font=font,fill='white')
    variants.save(OUT/'portrait-palette-preview.png')
    assert hashlib.sha256(editor.read_bytes()).hexdigest()==editor_hash
    report=dict(sourceKey=KEY,sourceClip=record['sourceClip'],donorSeconds=record['seconds'],direction=record['direction'],
        rawImage=str(raw_path),rawImageSHA256=hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        finalManifestSHA256=hashlib.sha256((ROOT/'output/ranger-balanced-frames/frames.json').read_bytes()).hexdigest(),
        settings=final['settings'],finishSettings=finish,fullCrop=full,compactCrop=compact,
        weaponBounds=geometry['weaponBounds'],weaponsRetainedInBothCrops=True,
        bodyFinishAlphaExact=True,groundShadowOmittedForGUI=True,poseReposed=False,
        mainPortraitSize=list(full_image.size),nativeSourceSizes=native_sizes,cardArea=[54,38],palette=PALETTE,
        editorIconSHA256=editor_hash,editorIconUnmodified=True,experimentalBowOrSheathIncluded=False,outputs=saved)
    (OUT/'provenance.json').write_text(json.dumps(report,indent=2))
    (OUT/'README.md').write_text(
        '# Ranger recruitment portrait\n\n'
        'Actual approved SC2 Ranger model/animation: `melee_smooth_primary_d02_f04`, `attack_front_01` at 0.2 seconds, '
        'with sword in the right hand and bow in the left. This is a donor attack preparation pose; no new pose or weapon transform was invented. '
        'It uses the approved balanced-v6/readable-v3 bake, camera elevation 30 degrees, body scale, cloth and body sharpening. No experimental bow/sheath geometry is included.\n\n'
        '`ranger-recruitment-portrait.png` is the main transparent, alpha-trimmed full figure. The `-compact` variant crops lower body while preserving '
        'both complete projected weapons. Neutral/red/blue/yellow variants use the existing native team-mask formula. The separate team-mask PNG '
        'stores source mask R with exact body alpha; no ground shadow is included in this GUI artwork. Optional 64/96-square and exact 54x38-card versions are supplied.\n\n'
        '`native-recruitment-comparison.png` shows actual extracted native Archer/Swordsman recruitment art and the existing editor icon. '
        'Each lower thumbnail is aspect-fitted into the new 54x38 logical portrait slot; its 4x enlargement is for inspection, not a claim of extra detail. '
        'The upper references use a common bounding area, not game-world scale, because recruitment portraits have their own authored composition.\n\n'
        'The original editor icon is hash-verified unchanged. No production runtime, source scene, atlas or installation was changed. '
        'All source and output hashes, crop bounds, weapon bounds and settings are in `provenance.json`.\n\n'
        'Reproduce: run Blender in background with 2 threads on `make_ranger_recruitment_portrait.py -- --project-in-blender`, '
        'then bundled Python on the same script without that option. The Blender pass only measures existing weapon projections; it neither renders nor saves a scene. '
        'The Python pass uses the approved raw beauty and the existing body finisher to omit only the ground shadow, then crops and resizes for the GUI.\n')
    print('RANGER_RECRUITMENT_PORTRAIT_DONE',json.dumps(dict(size=full_image.size,fullCrop=full,compactCrop=compact,weaponBounds=geometry['weaponBounds'])))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project-in-blender',action='store_true')
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    args=p.parse_args(argv)
    project() if args.project_in_blender else export()
