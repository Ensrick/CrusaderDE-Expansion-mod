"""Read-only vanilla sprite/mask extraction and reproducible style measurements."""
from pathlib import Path
import argparse, copy, json, math, sys
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
from PIL import Image,ImageDraw,ImageFont
import numpy as np

OUT=ROOT/'output/vanilla-style-reference'
OUT.mkdir(exist_ok=True)
p=argparse.ArgumentParser();p.add_argument('--extract',action='store_true');args=p.parse_args()
indices=list(range(8))+[27,67,99,123,131,259,387,640,641,642,643,688,690,696,703]+list(range(1360,1368))
selected={f'body_archer-{i}' for i in indices}
if args.extract:
    import UnityPy
    asset=Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/resources.assets')
    env=UnityPy.load(str(asset))
    textures={o.read().m_Name:o for o in env.objects if o.type.name=='Texture2D'}
    records=[];extra_groups=set()
    for obj in env.objects:
        if obj.type.name!='Sprite':continue
        name=obj.peek_name()
        candidate=name in selected
        if not candidate and not name.endswith('-3'):continue
        sprite=obj.read();tex=sprite.m_RD.texture.deref_parse_as_object()
        group=name.rsplit('-',1)[0]
        # Extra references share the same atlas, bounding memory use.
        extra=(not candidate and tex.m_Name=='body1Sprites' and group not in extra_groups and len(extra_groups)<4)
        if not candidate and not extra:continue
        if extra:extra_groups.add(group)
        color=sprite.image.convert('RGBA');color.save(OUT/(name+'.png'))
        mask_obj=textures[tex.m_Name+'_m']
        old=sprite.m_RD.texture
        sprite.m_RD.texture=copy.copy(old)
        sprite.m_RD.texture.m_PathID=mask_obj.path_id
        sprite.image.save(OUT/(name+'_m.png'))
        sprite.m_RD.texture=old
        raw=obj.read_typetree()
        records.append({'name':name,'texture':tex.m_Name,'maskTexture':tex.m_Name+'_m',
                        'ppu':raw['m_PixelsToUnits'],'pivot':raw['m_Pivot'],'rect':raw['m_Rect']})
    (OUT/'extracted-metadata.json').write_text(json.dumps(records,indent=2))
    print('EXTRACTED',len(records),'sprite/mask pairs',flush=True)

metadata={x['name']:x for x in json.loads((OUT/'extracted-metadata.json').read_text())}
allmeta={x['name']:x for x in json.loads((ROOT/'output/de-archer-ordered/metadata.json').read_text())}
stats=[]
for index in list(range(128))+list(range(688,704)):
    name=f'body_archer-{index}'
    with Image.open(ROOT/'output/de-archer-ordered'/(name+'.png')) as im:
        a=np.asarray(im.convert('RGBA'));h,w=a.shape[:2]
    record=allmeta[name];pivot=record['pivot']
    px,py=pivot['x']*w,(1-pivot['y'])*h
    y,x=np.mgrid[:h,:w]
    # A reproducible proxy. This excludes opaque black outline/body pixels.
    shadow=(a[:,:,:3].max(axis=2)<=2)&(a[:,:,3]>0)&(a[:,:,3]<230)&(y>=py-8)
    core=shadow&(a[:,:,3]>=100)
    sy,sx=np.where(shadow);weights=a[:,:,3][shadow].astype(float)
    alpha=a[:,:,3][core]
    row={'name':name,'groundAnchor':[px,py],'shadowPixels':int(shadow.sum()),
         'shadowCoreAlphaMedian':float(np.median(alpha)) if len(alpha) else None,
         'shadowAlphaMax':int(a[:,:,3][shadow].max()) if shadow.any() else None,
         'centroidOffset':[float(np.average(sx-px,weights=weights)),float(np.average(sy-py,weights=weights))],
         'boundsOffset':[int(sx.min()-px),int(sy.min()-py),int(sx.max()+1-px),int(sy.max()+1-py)]}
    stats.append(row)

mask_stats=[]
for name,record in metadata.items():
    im=Image.open(OUT/(name+'.png')).convert('RGBA');mask=Image.open(OUT/(name+'_m.png')).convert('RGBA')
    a=np.asarray(im);m=np.asarray(mask);y,x=np.mgrid[:im.height,:im.width]
    visible=a[:,:,3]>=100
    shadow=(a[:,:,:3].max(axis=2)<=2)&(a[:,:,3]>0)&(a[:,:,3]<230)&(y>=(1-record['pivot']['y'])*im.height-8)
    mask_stats.append({'name':name,'maskChannelRangesVisible':[[int(m[:,:,c][visible].min()),int(m[:,:,c][visible].max())] for c in range(4)],
         'maskShadowChannelMedian':[float(np.median(m[:,:,c][shadow])) for c in range(4)],
         'maskGreenAtRows':[[int(row),float(np.median(m[row,:,1][visible[row]]))] for row in range(im.height) if visible[row].any()]})

font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14)
big=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
names=[f'body_archer-{i}' for i in range(8)]+['body_archer-688','body_archer-259','body_archer-131','body_archer-1363']
cellw,cellh,top=240,300,68
sheet=Image.new('RGB',(cellw*6,cellh*2+top),(73,79,69));draw=ImageDraw.Draw(sheet)
draw.text((12,10),'Vanilla Archer: 2x nearest-neighbour pixels, fixed ground anchors',font=big,fill='white')
draw.text((12,38),'Cyan cross = native ground pivot. Shadows and edge darkening are already in the source PNG.',font=font,fill='white')
for n,name in enumerate(names):
    im=Image.open(OUT/(name+'.png')).convert('RGBA');meta=metadata[name]
    px,py=meta['pivot']['x']*im.width,(1-meta['pivot']['y'])*im.height
    x,y=(n%6)*cellw,(n//6)*cellh+top;gx,gy=x+115,y+206
    enlarged=im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST)
    sheet.paste(enlarged,(round(gx-px*2),round(gy-py*2)),enlarged)
    draw.line((gx-5,gy,gx+5,gy),fill='cyan');draw.line((gx,gy-5,gx,gy+5),fill='cyan')
    draw.text((x+6,y+270),name,font=font,fill='white')
sheet.save(OUT/'vanilla-colour-ground-anchors.png')

name='body_archer-688';im=Image.open(OUT/(name+'.png')).convert('RGBA');mask=Image.open(OUT/(name+'_m.png')).convert('RGBA')
a=np.asarray(im);y,x=np.mgrid[:im.height,:im.width];py=(1-metadata[name]['pivot']['y'])*im.height
shadow=(a[:,:,:3].max(axis=2)<=2)&(a[:,:,3]>0)&(a[:,:,3]<230)&(y>=py-8)
isolated=a.copy();isolated[:,:,3]=np.where(shadow,a[:,:,3],0)
views=[('Colour',im),('Shadow proxy',Image.fromarray(isolated)),('Team mask RGB',mask)]
for channel,label in [(0,'Mask R: team'),(1,'Mask G: cutaway'),(2,'Mask B: unused'),(3,'Mask A')]:
    v=np.zeros_like(a);v[:,:,:3]=np.asarray(mask)[:,:,channel,None];v[:,:,3]=np.where(a[:,:,3]>0,255,0)
    views.append((label,Image.fromarray(v)))
detail=Image.new('RGB',(224*7,530),(155,151,135));d=ImageDraw.Draw(detail)
d.text((10,8),'Original body_archer-688 / 3x pixels / shader mask channels',font=big,fill='black')
for col,(label,view) in enumerate(views):
    bigim=view.resize((view.width*3,view.height*3),Image.Resampling.NEAREST)
    detail.paste(bigim,(col*224+16,72),bigim)
    d.text((col*224+8,435),label,font=font,fill='black')
detail.save(OUT/'vanilla-shadow-mask-channels.png')

summary={'sampleCount':len(stats),'shadowProxyRule':'RGBmax<=2;0<alpha<230;imageY>=groundY-8',
 'shadowCoreAlphaMedianAcrossSprites':float(np.median([s['shadowCoreAlphaMedian'] for s in stats])),
 'shadowCentroidMedianOffset':[float(np.median([s['centroidOffset'][i] for s in stats])) for i in [0,1]],
 'shadowBoundsMedianOffset':[float(np.median([s['boundsOffset'][i] for s in stats])) for i in range(4)],
 'sprites':stats,'maskSamples':mask_stats}
(OUT/'measurements.json').write_text(json.dumps(summary,indent=2))
print(json.dumps({k:v for k,v in summary.items() if k not in ['sprites','maskSamples']},indent=2))
