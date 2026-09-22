"""Read-only strict cloth comparisons; outputs only in this review directory."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
REF=ROOT/'output/color-detail-review';NATIVE=REF/'native-military'
sources={
 'Native Swordsman':(NATIVE,'body_swordsman-3',64,[(13,50,19,67),(25,51,30,64)]),
 'Rejected':(ROOT/'output/ranger-direct-preview','walk_01_d00_f00',82,[(117,139,124,152),(130,139,138,151)]),
 'Ultra raw':(ROOT/'output/ranger-ultra-cloth20-raw','walk_01_d00_f00',82,[(117,139,124,152),(130,139,138,151)]),
 'Ultra finished':(ROOT/'output/ranger-ultra-cloth20','walk_01_d00_f00',82,[(117,139,124,152),(130,139,138,151)]),
 'Normal':(ROOT/'output/ranger-ultra-cloth20-normal','walk_01_d00_f00',82,[(117,139,124,152),(130,139,138,151)]),
 'Normal flipped':(ROOT/'output/ranger-ultra-cloth20-normalflip','walk_01_d00_f00',82,[(117,139,124,152),(130,139,138,151)]),
}
def metrics(a,region):
    p=a[:,:,:3][region].astype(float);y=p@np.array([.2126,.7152,.0722])
    q25,q75=np.percentile(y,[25,75])
    return {'pixels':len(p),'meanRGB':p.mean(0).round(3).tolist(),'medianRGB':np.median(p,axis=0).tolist(),
       'lumaPercentiles':{str(q):round(float(np.percentile(y,q)),3) for q in [10,25,50,75,90]},
       'shadedQuartileMeanRGB':p[y<=q25].mean(0).round(3).tolist(),
       'brightQuartileMeanRGB':p[y>=q75].mean(0).round(3).tolist(),
       'medianRedMinusBlue':float(np.median(p[:,0]-p[:,2])),
       'allRGBAtLeast254':int((p.min(1)>=254).sum())}
def detail(a,region):
    y=a[:,:,:3].astype(float)@np.array([.2126,.7152,.0722])
    okx=region[:,:-1]&region[:,1:];oky=region[:-1,:]&region[1:,:]
    delta=np.concatenate([np.abs(np.diff(y,axis=1))[okx],np.abs(np.diff(y,axis=0))[oky]])
    inner=region[1:-1,1:-1]&region[:-2,1:-1]&region[2:,1:-1]&region[1:-1,:-2]&region[1:-1,2:]
    lap=y[:-2,1:-1]+y[2:,1:-1]+y[1:-1,:-2]+y[1:-1,2:]-4*y[1:-1,1:-1]
    return {'adjacentLumaMean':round(float(delta.mean()),3),'adjacentLumaP90':round(float(np.percentile(delta,90)),3),
       'laplacianRMS':round(float(np.sqrt((lap[inner]**2).mean())),3),'pairs':len(delta),'laplacianSamples':int(inner.sum())}
records={};arrays={};regions={}
for label,(folder,key,ppu,rects) in sources.items():
    im=Image.open(folder/(key+'.png')).convert('RGBA');a=np.asarray(im)
    m=np.asarray(Image.open(folder/(key+'_m.png')).convert('RGBA'))
    region=np.zeros(a.shape[:2],bool)
    for x1,y1,x2,y2 in rects:region[y1:y2,x1:x2]=True
    region&=(a[:,:,3]>=250)&(m[:,:,0]<=32)
    size=(round(im.width*64/ppu),round(im.height*64/ppu));game=im.resize(size,Image.Resampling.NEAREST)
    rg=np.asarray(Image.fromarray(region).resize(size,Image.Resampling.NEAREST))
    panels=[]
    for r in rects:
        sel=np.zeros(region.shape,bool);x1,y1,x2,y2=r;sel[y1:y2,x1:x2]=True;sel&=region
        panels.append({'rect':r,'colour':metrics(a,sel)})
    records[label]={'source':str(folder/(key+'.png')),'ppu':ppu,'rectangles':rects,
        'sourceCloth':metrics(a,region),'sourceDetail':detail(a,region),
        'at64WorldPixelsCloth':metrics(np.asarray(game),rg),'at64WorldPixelsDetail':detail(np.asarray(game),rg),'panels':panels}
    arrays[label]=a;regions[label]=region

diffs={}
for label in ['Ultra finished','Normal','Normal flipped']:
    baseline='Ultra raw' if label=='Ultra finished' else 'Ultra finished'
    delta=arrays[label][:,:,:3].astype(float)-arrays[baseline][:,:,:3].astype(float)
    reg=regions[label]&regions[baseline]
    diffs[label]={'against':baseline,'clothMeanAbsoluteChannelDifference':np.abs(delta[reg]).mean(0).round(3).tolist(),
                 'clothMaxAbsoluteByte':float(np.abs(delta[reg]).max())}

font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14);title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
sheet=Image.new('RGB',(6*250,660),(87,94,80));draw=ImageDraw.Draw(sheet)
draw.text((12,10),'Strict lower-tunic comparison: same fixed semantic rectangles and game scale',font=title,fill='white')
for col,(label,(folder,key,ppu,rects)) in enumerate(sources.items()):
    a=arrays[label];im=Image.fromarray(a);b=(0,0,52,120) if ppu==64 else (103,64,155,193)
    vis=im.crop(b).resize(((b[2]-b[0])*3,(b[3]-b[1])*3),Image.Resampling.NEAREST)
    x=col*250+45;y=74;sheet.paste(vis,(x,y),vis);draw.text((col*250+10,42),label,font=font,fill='white')
    for x1,y1,x2,y2 in rects:draw.rectangle((x+(x1-b[0])*3,y+(y1-b[1])*3,x+(x2-b[0])*3-1,y+(y2-b[1])*3-1),outline='cyan')
    crop=im.crop((6,46,36,77) if ppu==64 else (112,135,142,156));scale=64/ppu
    crop=crop.resize((round(crop.width*scale),round(crop.height*scale)),Image.Resampling.NEAREST)
    crop=crop.resize((crop.width*5,crop.height*5),Image.Resampling.NEAREST);sheet.paste(crop,(col*250+40,483),crop)
    draw.text((col*250+8,640),'RGB '+str(records[label]['sourceCloth']['medianRGB']),font=font,fill='white')
sheet.save(OUT/'strict-cloth-comparison.png')

smeta={f['name']:f for f in json.loads((REF/'native-military-metadata.json').read_text())['sprites']}
def manifest(folder):return {f['key']:f for f in json.loads((folder/'frames.json').read_text())['frames']}
dirs=[0,2,3,6];rowlabels=['Native Swordsman','Rejected','Ultra finished','Normal','Normal flipped']
allfaces=Image.new('RGB',(920,1400),(104,110,89));d=ImageDraw.Draw(allfaces)
d.text((12,10),'Matched directions, 2x game-relative scale; native64PPU / Ranger82PPU',font=title,fill='white')
for row,label in enumerate(rowlabels):
    d.text((12,45+row*270),label,font=font,fill='white');folder=sources[label][0]
    mm=None if label=='Native Swordsman' else manifest(folder)
    for col,heading in enumerate(dirs):
        key=f'body_swordsman-{(3-heading)%8}' if mm is None else f'walk_01_d{heading:02d}_f00'
        rec=smeta[key] if mm is None else mm[key];im=Image.open(folder/(key+'.png')).convert('RGBA')
        ppu=64 if mm is None else 82
        pivot=[rec['pivot']['x'],rec['pivot']['y']] if mm is None else rec['ground_pivot']
        im=im.resize((round(im.width*128/ppu),round(im.height*128/ppu)),Image.Resampling.NEAREST)
        gx,gy=115+col*230,285+row*270
        allfaces.paste(im,(round(gx-pivot[0]*im.width),round(gy-(1-pivot[1])*im.height)),im)
allfaces.save(OUT/'five-candidate-facings.png')

# Compact source-faithful native-palette strip for the new candidate only.
palette={'Neutral':None,'Red':(.8,.109,.219),'Blue':(.058,.572,.831),'Yellow':(1,.823,.137)}
strip=Image.new('RGB',(1200,380),(104,110,89));d=ImageDraw.Draw(strip)
d.text((12,10),'Native Swordsman / ultrahigh cloth20 Ranger',font=title,fill='white')
d.text((12,40),'Actual source pixels and native team palette; 2x game-relative scale, unchanged ground pivots.',font=font,fill='white')
for col,(name,color) in enumerate(palette.items()):
    d.text((col*300+14,75),name,font=font,fill='white')
    for slot,label in enumerate(['Native Swordsman','Ultra finished']):
        folder,key,ppu,_=sources[label];im=Image.open(folder/(key+'.png')).convert('RGBA');a=np.asarray(im).copy()
        m=np.asarray(Image.open(folder/(key+'_m.png')).convert('RGBA'))
        if color:
            red=m[:,:,0,None].astype(float)/255
            a[:,:,:3]=np.rint(a[:,:,:3]*((1-red)+red*np.array(color))).clip(0,255).astype('uint8')
        rec=smeta[key] if slot==0 else manifest(folder)[key]
        pivot=[rec['pivot']['x'],rec['pivot']['y']] if slot==0 else rec['ground_pivot']
        im=Image.fromarray(a).resize((round(im.width*128/ppu),round(im.height*128/ppu)),Image.Resampling.NEAREST)
        gx,gy=col*300+(78 if slot==0 else 221),297
        strip.paste(im,(round(gx-pivot[0]*im.width),round(gy-(1-pivot[1])*im.height)),im)
        d.text((col*300+(40 if slot==0 else 193),358),'Swordsman' if slot==0 else'Ranger',font=font,fill='white')
strip.save(OUT/'swordsman-ultra-cloth20-team-strip.png')
highlight_audit=[]
for label in ['Rejected','Ultra finished','Normal','Normal flipped']:
    folder=sources[label][0]
    for heading in dirs:
        a=np.asarray(Image.open(folder/f'walk_01_d{heading:02d}_f00.png').convert('RGBA'));opaque=a[:,:,3]>=250
        highlight_audit.append({'candidate':folder.name,'direction':heading,'opaquePixels':int(opaque.sum()),
            'allRGBAtLeast254':int((a[:,:,:3][opaque].min(1)>=254).sum()),
            'anyChannel255':int((a[:,:,:3][opaque].max(1)==255).sum())})
report={'method':'Exact UI-agent semantic rectangles, alpha>=250 and teamR<=32. Bright/shade are upper/lower luma quartiles inside those cloth samples. Detail metrics are byte-luma gradients, not an absolute sharpness score; native and donor folds differ. Point resampling to64world pixels may depend on sample phase.',
        'cases':records,'deltas':diffs,'wholeSpriteHighlightAudit':highlight_audit}
(OUT/'metrics.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:{'medianRGB':v['sourceCloth']['medianRGB'],'shaded':v['sourceCloth']['shadedQuartileMeanRGB'],
      'bright':v['sourceCloth']['brightQuartileMeanRGB'],'worldCloth':v['at64WorldPixelsCloth'],'worldDetail':v['at64WorldPixelsDetail']} for k,v in records.items()},indent=2))
