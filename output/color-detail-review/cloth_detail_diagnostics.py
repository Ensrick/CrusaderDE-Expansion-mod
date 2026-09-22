"""Read-only source-pixel diagnostics. Outputs only into this owned review folder."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14)
large=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
sources={
 'Swordsman':(OUT/'native-military/body_swordsman-3.png',(0,0,52,120),64),
 'Ranger raw':(ROOT/'output/ranger-direct-preview-raw/walk_01_d00_f00.png',(103,64,155,193),82),
 'Ranger finished':(ROOT/'output/ranger-direct-preview/walk_01_d00_f00.png',(103,64,155,193),82),
}
images={k:Image.open(p).convert('RGBA') for k,(p,b,ppu) in sources.items()}
sheet=Image.new('RGB',(1020,910),(72,75,70));d=ImageDraw.Draw(sheet)
d.text((10,8),'Front source pixels: coordinate grid for cloth-only regions',font=large,fill='white')
for c,(name,(p,b,ppu)) in enumerate(sources.items()):
 x=c*340+40;y=75; im=images[name].crop(b).resize(((b[2]-b[0])*6,(b[3]-b[1])*6),Image.Resampling.NEAREST)
 sheet.paste(im,(x,y),im);d.text((c*340+10,37),name+f' ({ppu} PPU)',font=font,fill='white')
 for px in range(b[0],b[2],5):
  sx=x+(px-b[0])*6;d.line((sx,y,sx,y+im.height),fill=(105,105,105));d.text((sx-6,y-22),str(px),font=font,fill='white')
 for py in range(b[1],b[3],5):
  sy=y+(py-b[1])*6;d.line((x,sy,x+im.width,sy),fill=(105,105,105));d.text((c*340+4,sy-5),str(py),font=font,fill='white')
sheet.save(OUT/'cloth-source-grid.png')

# Human-selected front lower-tunic interiors, excluding armour, skin, belts,
# boots, weapon, silhouette and the coloured hem. Rectangles are half-open.
rectangles={
 'Swordsman':[(13,50,19,67),(25,51,30,64)],
 'Ranger raw':[(117,139,124,152),(130,139,138,151)],
 'Ranger finished':[(117,139,124,152),(130,139,138,151)],
}
def metric(a,region):
 rgb=a[:,:,:3].astype(float);p=rgb[region];luma=p@np.array([.2126,.7152,.0722])
 return dict(pixels=len(p),meanRGB=p.mean(0).round(3).tolist(),medianRGB=np.median(p,axis=0).round(3).tolist(),
  lumaPercentiles={str(q):round(float(np.percentile(luma,q)),3) for q in (10,25,50,75,90)},
  medianRedMinusBlue=round(float(np.median(p[:,0]-p[:,2])),3),
  meanSaturation=round(float(np.mean((p.max(1)-p.min(1))/np.maximum(p.max(1),1))),5))
def local_detail(a,region):
 rgb=a[:,:,:3].astype(float);y=rgb@np.array([.2126,.7152,.0722])
 okx=region[:,:-1]&region[:,1:];oky=region[:-1,:]&region[1:,:]
 delta=np.concatenate([np.abs(np.diff(y,axis=1))[okx],np.abs(np.diff(y,axis=0))[oky]])
 inner=region[1:-1,1:-1]&region[:-2,1:-1]&region[2:,1:-1]&region[1:-1,:-2]&region[1:-1,2:]
 lap=y[:-2,1:-1]+y[2:,1:-1]+y[1:-1,:-2]+y[1:-1,2:]-4*y[1:-1,1:-1]
 return dict(adjacentLumaMean=round(float(delta.mean()),3),adjacentLumaP90=round(float(np.percentile(delta,90)),3),
  laplacianRMS=round(float(np.sqrt((lap[inner]**2).mean())),3),pairs=len(delta),laplacianSamples=int(inner.sum()))
regions={}; stats={}
detail=Image.new('RGB',(1140,740),(84,88,81));dd=ImageDraw.Draw(detail)
dd.text((10,8),'Cloth-only audit: source rectangles exclude metal / belts / skin / outline',font=large,fill='white')
dd.text((10,39),'Upper: native-resolution patches marked. Lower: 64 pixels/world unit, then 5x nearest for inspection.',font=font,fill='white')
for c,(name,(p,b,ppu)) in enumerate(sources.items()):
 a=np.asarray(images[name]);region=np.zeros(a.shape[:2],bool)
 for x1,y1,x2,y2 in rectangles[name]:region[y1:y2,x1:x2]=True
 region&=a[:,:,3]>=250
 if name=='Swordsman':mask=np.asarray(Image.open(OUT/'native-military/body_swordsman-3_m.png'))
 else:mask=np.asarray(Image.open(ROOT/'output/ranger-direct-preview/walk_01_d00_f00_m.png'))
 region&=mask[:,:,0]<=32
 regions[name]=region
 stats[name]={'source':str(p),'PPU':ppu,'rectangles':rectangles[name],'sourceCloth':metric(a,region),'sourceDetail':local_detail(a,region)}
 stats[name]['individualPanels']=[]
 for x1,y1,x2,y2 in rectangles[name]:
  panel=np.zeros(region.shape,bool);panel[y1:y2,x1:x2]=True;panel&=region
  stats[name]['individualPanels'].append({'rect':[x1,y1,x2,y2],'cloth':metric(a,panel)})
 opaque=a[:,:,3]>=250; yy,xx=np.where(opaque)
 stats[name]['opaqueBodyBounds']=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
 stats[name]['opaqueBodyPixels']=int(opaque.sum())
 stats[name]['opaqueBoundsAt64WorldPixels']=[round(float((xx.max()+1-xx.min())*64/ppu),2),round(float((yy.max()+1-yy.min())*64/ppu),2)]
 clothcrop=images[name].crop((6,46,36,77) if name=='Swordsman' else (112,135,142,156))
 show=images[name].crop(b).resize(((b[2]-b[0])*3,(b[3]-b[1])*3),Image.Resampling.NEAREST)
 x=c*380+40;y=95;detail.paste(show,(x,y),show);dd.text((c*380+10,66),name,font=large,fill='white')
 for x1,y1,x2,y2 in rectangles[name]:
  dd.rectangle((x+3*(x1-b[0]),y+3*(y1-b[1]),x+3*(x2-b[0])-1,y+3*(y2-b[1])-1),outline='cyan',width=1)
 # Actual game-relative point sampling first. Never normalize subjects to equal height.
 scale=64/ppu; size=(round(images[name].width*scale),round(images[name].height*scale))
 game=images[name].resize(size,Image.Resampling.NEAREST)
 gamereg=np.asarray(Image.fromarray(region).resize(size,Image.Resampling.NEAREST))
 stats[name]['at64WorldPixelsCloth']=metric(np.asarray(game),gamereg)
 stats[name]['at64WorldPixelsDetail']=local_detail(np.asarray(game),gamereg)
 bbox=(np.array(b)*scale).round().astype(int);vis=game.crop(tuple(bbox))
 vis=vis.resize((vis.width*2,vis.height*2),Image.Resampling.NEAREST)
 detail.paste(vis,(c*380+220,150),vis)
 cc=clothcrop.resize((round(clothcrop.width*scale),round(clothcrop.height*scale)),Image.Resampling.NEAREST)
 cc=cc.resize((cc.width*5,cc.height*5),Image.Resampling.NEAREST)
 detail.paste(cc,(c*380+40,550),cc)
 dd.text((c*380+10,510),'Lower tunic: same world scale',font=font,fill='white')
 dd.text((c*380+10,710),str(stats[name]['sourceCloth']['medianRGB'])+' median RGB',font=font,fill='white')
detail.save(OUT/'cloth-semantic-regions.png')

# Pixelwise finisher effect on precisely the same cloth samples.
raw=np.asarray(images['Ranger raw']).astype(float);finished=np.asarray(images['Ranger finished']).astype(float)
reg=regions['Ranger raw'];diff=(finished-raw)[reg,:3]
stats['finisherClothDelta']={'meanRGB':diff.mean(0).round(3).tolist(),'meanAbsoluteRGB':np.abs(diff).mean(0).round(3).tolist(),'maximumAbsoluteByte':float(np.abs(diff).max())}
model=json.loads((ROOT/'output/ranger-model.json').read_text())
stats['sourceMesh']={'vertices':len(model['positions']),'triangles':len(model['indices'])//3}
stats['textures']={}
for texture in ('ranger.colour.dds','ranger.normals.dds','ranger_low.colour.dds','ranger_low.normals.dds'):
 im=Image.open(ROOT/'source-assets/textures/characters/ranger'/texture)
 stats['textures'][texture]={'dimensions':list(im.size),'mode':im.mode}
stats['method']='Semantic rectangles exclude armour, skin, belts, boots and coloured hem; alpha>=250 and team R<=32. Byte-luma/gradient, not physical luminance or an absolute sharpness score. Patches differ in authored folds. 64-world-pixel images use point filtering like the current runtime; nearest sampling phase can affect individual measurements.'
(OUT/'cloth-detail-metrics.json').write_text(json.dumps(stats,indent=2))
print(json.dumps(stats,indent=2))
