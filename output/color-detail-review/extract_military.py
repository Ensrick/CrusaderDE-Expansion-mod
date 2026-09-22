"""Read-only native military sprite/mask extraction and reference-sheet creation."""
from pathlib import Path
import argparse,copy,json,re,sys,hashlib
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
import UnityPy
from PIL import Image,ImageDraw,ImageFont
import numpy as np

p=argparse.ArgumentParser()
p.add_argument('--inventory',action='store_true')
p.add_argument('--groups',nargs='+')
args=p.parse_args()
asset=Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/resources.assets')
env=UnityPy.load(str(asset))
groups=Counter();sprites={};textures={}
for obj in env.objects:
    if obj.type.name=='Texture2D': textures[obj.peek_name()]=obj
    elif obj.type.name=='Sprite':
        name=obj.peek_name()
        match=re.fullmatch(r'(.+)-(\d+)(x?)',name)
        if match:
            groups[match[1]]+=1
            if not match[3] and int(match[2]) in range(8): sprites[name]=obj
(OUT/'native-sprite-inventory.json').write_text(json.dumps(dict(sorted(groups.items())),indent=2))
if args.inventory:
    print(json.dumps({k:v for k,v in sorted(groups.items()) if 'body' in k.lower()},indent=2))
    raise SystemExit
if not args.groups: raise SystemExit('Provide explicit --groups after inspecting inventory.')
images=OUT/'native-military';images.mkdir(exist_ok=True)
records=[]
for group in args.groups:
    for index in range(8):
        name=f'{group}-{index}'
        if name not in sprites: continue
        obj=sprites[name];sprite=obj.read();texture=sprite.m_RD.texture.deref_parse_as_object()
        mask_name=texture.m_Name+'_m'
        if mask_name not in textures: raise ValueError(f'Missing matching native mask for{name}: {mask_name}')
        color=sprite.image.convert('RGBA')
        original=sprite.m_RD.texture
        sprite.m_RD.texture=copy.copy(original)
        sprite.m_RD.texture.m_PathID=textures[mask_name].path_id
        mask=sprite.image.convert('RGBA')
        sprite.m_RD.texture=original
        assert color.size==mask.size
        color.save(images/(name+'.png'));mask.save(images/(name+'_m.png'))
        raw=obj.read_typetree();a=np.asarray(color);m=np.asarray(mask);opaque=a[:,:,3]>=250
        y=a[:,:,:3]@np.array([.2126,.7152,.0722]);team=opaque&(m[:,:,0]>=128)
        record={'name':name,'group':group,'facing':index,'texture':texture.m_Name,'maskTexture':mask_name,
                'ppu':raw['m_PixelsToUnits'],'pivot':raw['m_Pivot'],'rect':raw['m_Rect'],
                'opaquePixels':int(opaque.sum()),'bodyLumaMedian':float(np.median(y[opaque])),
                'teamCoveragePercent':float(100*team.sum()/max(opaque.sum(),1)),
                'teamLumaMedian':float(np.median(y[team])) if team.any() else None,
                'teamMeanRgb':a[:,:,:3][team].mean(0).round(3).tolist() if team.any() else None}
        records.append(record)
    print('EXTRACTED',group,flush=True)
    # Keep at most the latest color/mask pair plus one previous pair. Unit atlases
    # can be large; reference sampling must not retain the whole game's textures.
    if 'sprite' in locals():
        cache=sprite.assets_file._cache
        if len(cache)>4:
            keep={original.path_id,textures[mask_name].path_id}
            for cachekey in list(cache):
                if cachekey not in keep:
                    cached=cache.pop(cachekey)
                    if isinstance(cached,Image.Image): cached.close()
(OUT/'native-military-metadata.json').write_text(json.dumps({'source':str(asset),'groups':args.groups,'sprites':records},indent=2))
summary=[]
for group in args.groups:
    rows=[r for r in records if r['group']==group]
    if not rows:continue
    summary.append({'group':group,'facings':len(rows),
        'bodyLumaMedianAcrossFacings':float(np.median([r['bodyLumaMedian'] for r in rows])),
        'teamCoverageMedianPercent':float(np.median([r['teamCoveragePercent'] for r in rows])),
        'teamLumaMedianAcrossFacings':float(np.median([r['teamLumaMedian'] for r in rows if r['teamLumaMedian'] is not None]))
            if any(r['teamLumaMedian'] is not None for r in rows) else None})
(OUT/'native-military-summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
