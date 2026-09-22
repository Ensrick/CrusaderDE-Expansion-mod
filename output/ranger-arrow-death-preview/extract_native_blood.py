"""Read-only native corpse reference sampling into this isolated preview."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT/'.deps'))
import UnityPy
SOURCE=Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/resources.assets')
env=UnityPy.load(str(SOURCE));folder=OUT/'native';folder.mkdir(exist_ok=True)
names={f'body_swordsman-{i}' for i in range(640,1088,8)}|{f'body_archer-{i}' for i in (1352,1355,1360,1363,1365)}
rows=[]
for obj in env.objects:
    if obj.type.name!='Sprite' or obj.peek_name() not in names:continue
    sprite=obj.read();name=sprite.m_Name;im=sprite.image.convert('RGBA');pixels=np.asarray(im);raw=obj.read_typetree()
    # Saturated red selects the neutral sprite's blood, not its white team cloth.
    rgb=pixels[:,:,:3].astype(float)
    red=(pixels[:,:,3]>=100)&(rgb[:,:,0]>=40)&(rgb[:,:,0]>2*rgb[:,:,1]+20)&(rgb[:,:,0]>2*rgb[:,:,2]+20)
    y,x=np.where(red)
    bounds=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)] if len(x) else None
    im.save(folder/(name+'.png'))
    rows.append(dict(name=name,ppu=raw['m_PixelsToUnits'],pivot=raw['m_Pivot'],size=im.size,
                     redPixels=int(red.sum()),redBounds=bounds,redMedianRGB=np.median(rgb[red],axis=0).tolist() if red.any() else None))
    cache=sprite.assets_file._cache
    if len(cache)>2:
        for key in list(cache)[:-2]:
            cached=cache.pop(key)
            if isinstance(cached,Image.Image):cached.close()
chosen=[r for r in rows if r['name'].startswith('body_archer-')]
swords=[r for r in rows if r['name'].startswith('body_swordsman-') and r['size'][0]>r['size'][1] and r['redPixels']>10]
chosen+=sorted(swords,key=lambda r:int(r['name'].rsplit('-',1)[1]))[-7:]
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14);title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
sheet=Image.new('RGB',(1000,80+260*((len(chosen)+3)//4)),(104,110,89));d=ImageDraw.Draw(sheet)
d.text((12,10),'Native death / corpse blood references',font=title,fill='white')
d.text((12,40),'Actual neutral native sprites at 2x source scale. Saturated red regions supply size and color guidance.',font=font,fill='white')
for i,row in enumerate(chosen):
    x=(i%4)*250;y=80+(i//4)*260;im=Image.open(folder/(row['name']+'.png')).convert('RGBA')
    im=im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST)
    sheet.paste(im,(x+(250-im.width)//2,y+38),im)
    d.text((x+9,y+7),row['name'],font=font,fill='white')
    d.text((x+9,y+211),f"Blood {row['redPixels']} px; RGB {row['redMedianRGB']}",font=font,fill='white')
sheet.save(OUT/'native-blood-reference-sheet.png')
(OUT/'native-blood-references.json').write_text(json.dumps(dict(source=str(SOURCE),allSamples=rows,selected=chosen),indent=2))
print(json.dumps(chosen,indent=2))
