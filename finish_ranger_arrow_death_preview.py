"""Finish only the isolated ranged-death prototype and make review media."""
from pathlib import Path
import json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from ranger_body_finish import finish_body
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output/ranger-arrow-death-preview';RAW=OUT/'raw';FIN=OUT/'frames'
FIN.mkdir(exist_ok=True)
manifest=json.loads((RAW/'frames.json').read_text());cfg=manifest['settings']
assert len(manifest['frames'])==48,'Wait for both complete 24-pose render tracks'
assert cfg['lighting']=='balanced-v6' and cfg['cameraElevation']==30 and cfg['pixelsPerUnit']==82
finished=[];checks=[]
for rec in manifest['frames']:
    body=Image.open(RAW/rec['image']).convert('RGBA');mask_source=np.asarray(Image.open(RAW/rec['mask']).convert('RGBA'))
    original_alpha=body.getchannel('A');w,h=body.size
    shadow=Image.new('L',(w*3,h*3));d=ImageDraw.Draw(shadow)
    for tri in json.loads((RAW/rec['shadowGeometry']).read_text()):d.polygon([(round(x*3),round(y*3)) for x,y in tri],fill=255)
    shadow=shadow.resize((w,h),Image.Resampling.LANCZOS).point(lambda x:round(x*149/255))
    layer=Image.new('RGBA',(w,h));layer.putalpha(shadow)
    pool=Image.new('RGBA',(w*3,h*3))
    growth=rec['bloodPoolGrowth']
    if growth:
        points=np.array(rec['bloodPoolGroundPolygon']);center=points.mean(axis=0)
        points=center+(points-center)*growth
        pd=ImageDraw.Draw(pool)
        # Ground polygon is authored, not extracted artwork. Native refs set
        # the saturated dark-red palette and approximate visible footprint.
        pd.polygon([(round(x*3),round(y*3)) for x,y in points],fill=(151,2,3,245))
        inner=center+(points-center)*.78
        pd.polygon([(round(x*3),round(y*3)) for x,y in inner],fill=(185,5,5,255))
    pool=pool.resize((w,h),Image.Resampling.LANCZOS)
    body=finish_body(body,midtone_gamma=1,saturation=1.1,sharp_amount=.8)
    assert body.getchannel('A').tobytes()==original_alpha.tobytes()
    base=Image.alpha_composite(layer,pool)
    result=Image.alpha_composite(base,body)
    alpha=np.asarray(result)[:,:,3];body_alpha=np.asarray(original_alpha)
    m=np.zeros((h,w,4),np.uint8)
    m[:,:,0]=np.rint(mask_source[:,:,0]*body_alpha.astype(float)/np.maximum(alpha.astype(float),1)).astype('uint8')
    ground_y=(1-rec['ground_pivot'][1])*h
    m[:,:,1]=np.clip(np.rint(cfg['maskGreenIntercept']+cfg['maskGreenSlope']*(np.arange(h)[:,None]-ground_y)),0,255).astype('uint8')
    m[:,:,3]=alpha;m[alpha==0]=0
    assert np.all(m[:,:,0][body_alpha==0]==0),'Blood and shadow must not be team colored'
    bounds=result.getchannel('A').getbbox()
    assert bounds and 0<bounds[0] and 0<bounds[1] and bounds[2]<w and bounds[3]<h
    result.save(FIN/rec['image']);Image.fromarray(m).save(FIN/rec['mask'])
    pool.save(FIN/(rec['key']+'_blood.png'))
    finished.append(dict(rec))
    checks.append(dict(key=rec['key'],noClipping=True,bodyAlphaExact=True,maskAlphaExact=True,
                       nonTeamGroundBlood=True,poolVisible=growth>0,poolAlphaMass=float(np.asarray(pool)[:,:,3].sum()/255)))
manifest['frames']=finished;manifest['finishSettings']=dict(outline=False,midtoneGamma=1,saturation=1.1,sharpAmount=.8,
    shadowAlpha=149,bloodCompositing='ground shadow -> non-team ground blood -> body',bloodOnlyFinalSamples=[22,23])
(FIN/'frames.json').write_text(json.dumps(manifest,indent=2))
(OUT/'finish-validation.json').write_text(json.dumps(dict(passStatus=True,frames=len(checks),checks=checks,
    prototypeOnly=True,installedAssetsChanged=False),indent=2))

font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14)
small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',12)
title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',19)
scale=128/82;images={};extents=[]
for rec in finished:
    im=Image.open(FIN/rec['image']).convert('RGBA');im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
    anchor=(rec['ground_pivot'][0]*im.width,(1-rec['ground_pivot'][1])*im.height)
    b=im.getchannel('A').getbbox();extents.append((b[0]-anchor[0],b[1]-anchor[1],b[2]-anchor[0],b[3]-anchor[1]))
    images[rec['key']]=(im,anchor)
left=math.floor(min(x[0] for x in extents))-10;right=math.ceil(max(x[2] for x in extents))+10
top=math.floor(min(x[1] for x in extents))-10;bottom=math.ceil(max(x[3] for x in extents))+10
width=max(340,right-left);height=60+bottom-top+35
ground=(-left+(width-(right-left))//2,60-top)
def panel(rec,team=False):
    im,anchor=images[rec['key']];im=im.copy()
    if team:
        a=np.array(Image.open(FIN/rec['image']).convert('RGBA'));mask=np.asarray(Image.open(FIN/rec['mask']).convert('RGBA'))
        red=mask[:,:,0,None]/255
        a[:,:,:3]=np.rint(a[:,:,:3]*((1-red)+red*np.array([.8,.109,.219]))).clip(0,255).astype('uint8')
        im=Image.fromarray(a).resize(im.size,Image.Resampling.NEAREST)
    canvas=Image.new('RGBA',(width,height),(104,110,89,255));canvas.alpha_composite(im,(round(ground[0]-anchor[0]),round(ground[1]-anchor[1])))
    d=ImageDraw.Draw(canvas)
    d.text((10,6),'Ranged death prototype / actual donor fall',font=font,fill='white')
    d.text((10,27),f"Facing {rec['direction']} / pose {rec['sample']:02d} / source {rec['seconds']:.2f}s",font=small,fill='white')
    d.text((10,height-27),'Offline authored timing; approval preview, not installed',font=small,fill='white')
    return canvas.convert('RGB')
for direction in (0,3):
    seq=[r for r in finished if r['direction']==direction]
    times=[r['seconds'] for r in seq];durations=[max(20,round((b-a)*100)*10) for a,b in zip(times,times[1:])]+[1200]
    for team in (False,True):
        frames=[panel(rec,team) for rec in seq]
        # One palette avoids per-frame color pumping in the review GIF.
        sample=Image.new('RGB',(width*6,height*4))
        for i,im in enumerate(frames):sample.paste(im,((i%6)*width,(i//6)*height))
        palette=sample.quantize(colors=255,method=Image.Quantize.MEDIANCUT)
        gif=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in frames]
        name=f"arrow-death-d{direction:02d}-{'red' if team else 'neutral'}.gif"
        gif[0].save(OUT/name,save_all=True,append_images=gif[1:],duration=durations,loop=0,disposal=2,optimize=False)
    selected=(0,1,3,7,12,17,22,23)
    contact=Image.new('RGB',(width*4,height*2+45),(104,110,89));d=ImageDraw.Draw(contact)
    d.text((10,10),f'Facing {direction}: impact, brief recoil, authored backward fall, grounded final blood',font=title,fill='white')
    for i,index in enumerate(selected):contact.paste(panel(seq[index]),((i%4)*width,45+(i//4)*height))
    contact.save(OUT/f'arrow-death-d{direction:02d}-contact.png')
    panel(seq[-1]).save(OUT/f'arrow-death-d{direction:02d}-corpse.png')
print('ARROW_DEATH_FINISHED',len(finished))
