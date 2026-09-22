"""Isolated blood-only edit of exact approved melee death buffers, no rerender."""
from pathlib import Path
import json,math,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
PREVIEW=Path(__file__).resolve().parent;ROOT=PREVIEW.parents[1];OUT=PREVIEW/'melee-blood-only';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT));from ranger_body_finish import finish_body
RAW=ROOT/'output/ranger-balanced-raw';APPROVED=ROOT/'output/ranger-balanced-frames'
raw_manifest=json.loads((RAW/'frames.json').read_text());cfg=raw_manifest['settings']
rf={r['key']:r for r in raw_manifest['frames']}
approved_manifest=json.loads((APPROVED/'frames.json').read_text());af={r['key']:r for r in approved_manifest['frames']}
geometry=json.loads((PREVIEW/'death-ground-geometry.json').read_text())
ground={r['direction']:r for r in geometry['meleeBloodGroundProjections']}
rows=[];prepared={};extents=[];scale=128/82
for direction in (0,3):
    for sample in (22,23):
        key=f'death_native_d{direction:02d}_f{sample:02d}';rec=rf[key];approved=af[key]
        assert not rec.get('arrowVisible',False) and not rec.get('swordVisible',False)
        original=Image.open(APPROVED/approved['image']).convert('RGBA');body=Image.open(RAW/rec['image']).convert('RGBA')
        body_alpha=np.asarray(body)[:,:,3];mask_source=np.asarray(Image.open(RAW/rec['mask']).convert('RGBA'))
        w,h=body.size;assert (w,h)==(384,384)
        shadow=Image.new('L',(w*3,h*3));d=ImageDraw.Draw(shadow)
        for tri in json.loads((RAW/rec['shadowGeometry']).read_text()):d.polygon([(round(x*3),round(y*3)) for x,y in tri],fill=255)
        shadow=shadow.resize((w,h),Image.Resampling.LANCZOS).point(lambda value:round(value*149/255))
        layer=Image.new('RGBA',(w,h));layer.putalpha(shadow)
        body=finish_body(body,midtone_gamma=1,saturation=1.1,sharp_amount=.8)
        baseline=Image.alpha_composite(layer,body)
        assert baseline.tobytes()==original.tobytes(),(key,'Approved sprite must reconstruct byte-for-byte before adding blood')
        points=np.array(ground[direction]['polygonPixels']);center=points.mean(0);growth=.65 if sample==22 else 1
        points=center+(points-center)*growth
        pool=Image.new('RGBA',(w*3,h*3));d=ImageDraw.Draw(pool)
        d.polygon([(round(x*3),round(y*3)) for x,y in points],fill=(151,2,3,245))
        inner=center+(points-center)*.78;d.polygon([(round(x*3),round(y*3)) for x,y in inner],fill=(185,5,5,255))
        pool=pool.resize((w,h),Image.Resampling.LANCZOS)
        result=Image.alpha_composite(Image.alpha_composite(layer,pool),body)
        before,after=np.asarray(original),np.asarray(result);pool_alpha=np.asarray(pool)[:,:,3]
        assert np.array_equal(before[body_alpha==255],after[body_alpha==255]),(key,'Opaque approved body changed')
        assert np.array_equal(before[pool_alpha==0],after[pool_alpha==0]),(key,'Change outside ground blood footprint')
        alpha=after[:,:,3];mask=np.zeros((h,w,4),np.uint8)
        mask[:,:,0]=np.rint(mask_source[:,:,0]*body_alpha.astype(float)/np.maximum(alpha.astype(float),1)).astype('uint8')
        ground_y=(1-rec['ground_pivot'][1])*h
        mask[:,:,1]=np.clip(np.rint(cfg['maskGreenIntercept']+cfg['maskGreenSlope']*(np.arange(h)[:,None]-ground_y)),0,255).astype('uint8')
        mask[:,:,3]=alpha;mask[alpha==0]=0
        assert np.all(mask[:,:,0][body_alpha==0]==0)
        bounds=result.getchannel('A').getbbox();assert 0<bounds[0] and 0<bounds[1] and bounds[2]<w and bounds[3]<h
        original.save(OUT/(key+'-before.png'));result.save(OUT/(key+'-after.png'));Image.fromarray(mask).save(OUT/(key+'-after_m.png'))
        pool.save(OUT/(key+'-blood.png'))
        for label,im in (('before',original),('after',result)):
            im=im.resize((round(w*scale),round(h*scale)),Image.Resampling.NEAREST)
            anchor=(rec['ground_pivot'][0]*im.width,(1-rec['ground_pivot'][1])*im.height);b=im.getchannel('A').getbbox()
            prepared[(key,label)]=(im,anchor)
            extents.append((b[0]-anchor[0],b[1]-anchor[1],b[2]-anchor[0],b[3]-anchor[1]))
        rows.append(dict(key=key,direction=direction,sample=sample,sourceClip=rec['sourceClip'],seconds=rec['seconds'],
                         approvedReconstructionByteExact=True,opaqueBodyPixelsByteExact=True,bodyMotionAndCameraUnchanged=True,
                         pixelsOutsideGroundPoolByteExact=True,groundBloodNotTeamColored=True,poolGrowth=growth,
                         groundCenterWorld=ground[direction]['groundCenterWorld'],poolPlaneZ=0,
                         finalCorpseReuse=sample==23,noClipping=True,arrowAdded=False))
left=math.floor(min(e[0] for e in extents))-12;right=math.ceil(max(e[2] for e in extents))+12
top=math.floor(min(e[1] for e in extents))-12;bottom=math.ceil(max(e[3] for e in extents))+12
width=max(360,right-left);height=55+bottom-top+32;anchor=(-left+(width-(right-left))//2,55-top)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',12);title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',19)
def panel(row,label):
    canvas=Image.new('RGBA',(width,height),(104,110,89,255));im,pivot=prepared[(row['key'],label)]
    canvas.alpha_composite(im,(round(anchor[0]-pivot[0]),round(anchor[1]-pivot[1])))
    d=ImageDraw.Draw(canvas)
    d.text((10,8),('Approved melee fall' if label=='before' else 'Same approved pose + ground blood'),font=font,fill='white')
    d.text((10,29),f"Facing {row['direction']} / pose {row['sample']:02d}"+(' / persistent corpse' if row['sample']==23 else ' / pool starts'),font=small,fill='white')
    d.text((10,height-25),'Exact body pixels and motion; no arrow; isolated preview',font=small,fill='white')
    return canvas.convert('RGB')
for name,selected in [('melee-blood-final-two-poses.png',rows),('melee-blood-corpse-comparison.png',[r for r in rows if r['sample']==23])]:
    sheet=Image.new('RGB',(width*2,height*len(selected)+48),(104,110,89));d=ImageDraw.Draw(sheet)
    d.text((10,11),'Approved melee death: blood only, unchanged fall and corpse',font=title,fill='white')
    for i,row in enumerate(selected):
        for j,label in enumerate(('before','after')):sheet.paste(panel(row,label),(j*width,48+i*height))
    sheet.save(OUT/name)
report=dict(passStatus=True,sourceRaw=str(RAW),sourceFinished=str(APPROVED),installedAssetsChanged=False,
            newArrowAdded=False,bodyMotionChanged=False,cameraOrShadowChanged=False,groundPoolOnlyFinalPoses=[22,23],frames=rows)
(OUT/'validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
