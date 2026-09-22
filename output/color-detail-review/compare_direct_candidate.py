"""Reference-only comparison of the final packed-alpha Ranger and native Swordsman."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
RDIR=ROOT/'output/ranger-direct-preview'
SDIR=OUT/'native-military'
rmanifest=json.loads((RDIR/'frames.json').read_text())
rmeta={f['key']:f for f in rmanifest['frames']}
smeta={f['name']:f for f in json.loads((OUT/'native-military-metadata.json').read_text())['sprites']}
palette={'red':(.8,.109,.219),'blue':(.058,.572,.831),'yellow':(1,.823,.137)}

def pair(direction):
    rkey=f'walk_01_d{direction:02d}_f00';skey=f'body_swordsman-{(3-direction)%8}'
    return [('Swordsman',skey,SDIR,smeta[skey]),('Ranger',rkey,RDIR,rmeta[rkey])]

def read(kind,name,folder,record):
    image=folder/(record['image'] if kind=='Ranger' else name+'.png')
    mask=folder/(record['mask'] if kind=='Ranger' else name+'_m.png')
    return np.asarray(Image.open(image).convert('RGBA')),np.asarray(Image.open(mask).convert('RGBA'))

def tint(a,m,color):
    out=a.copy()
    if color in palette:
        red=m[:,:,0,None].astype(float)/255
        out[:,:,:3]=np.rint(a[:,:,:3].astype(float)*((1-red)+red*np.array(palette[color]))).clip(0,255).astype(np.uint8)
    return out

def region_metrics(rgb,region):
    if not region.any():return None
    pix=rgb[region].astype(float)
    luma=pix@np.array([.2126,.7152,.0722]);mx,mn=pix.max(1),pix.min(1)
    return {'pixels':len(pix),'meanRGB':pix.mean(0).round(3).tolist(),
        'medianLuma':float(np.median(luma)),'medianChroma':float(np.median(mx-mn)),
        'medianSaturation':float(np.median((mx-mn)/np.maximum(mx,1))),
        'meanRedMinusBlue':float((pix[:,0]-pix[:,2]).mean())}

rows=[]
for direction in range(8):
    for kind,name,folder,record in pair(direction):
        a,m=read(kind,name,folder,record);opaque=a[:,:,3]>=250
        y=a[:,:,:3]@np.array([.2126,.7152,.0722]);rgb=a[:,:,:3].astype(float)
        sat=(rgb.max(2)-rgb.min(2))/np.maximum(rgb.max(2),1)
        team=opaque&(m[:,:,0]>=224)
        neutral=opaque&(m[:,:,0]<=32)&(y>=130)&(sat<=.30)
        rows.append({'kind':kind,'rangerDirection':direction,'source':name,
            'strongTeamCoveragePercent':float(100*team.sum()/opaque.sum()),
            'strongTeam':{color:region_metrics(tint(a,m,color)[:,:,:3],team) for color in ['neutral',*palette]},
            'brightNeutralProxy':region_metrics(a[:,:,:3],neutral),
            'opaqueWhiteClipPercent':float(100*np.all(a[:,:,:3][opaque]>=254,axis=1).mean())})
summary={}
for kind in ['Swordsman','Ranger']:
    subset=[r for r in rows if r['kind']==kind]
    summary[kind]={'strongTeamCoveragePercent':float(np.median([r['strongTeamCoveragePercent'] for r in subset])),
        'strongTeam':{color:{'meanRGB':np.mean([r['strongTeam'][color]['meanRGB'] for r in subset if r['strongTeam'][color]],axis=0).round(3).tolist(),
            'medianAcrossFacingsLuma':float(np.median([r['strongTeam'][color]['medianLuma'] for r in subset if r['strongTeam'][color]])),
            'medianAcrossFacingsChroma':float(np.median([r['strongTeam'][color]['medianChroma'] for r in subset if r['strongTeam'][color]]))} for color in ['neutral',*palette]},
        'brightNeutralProxyMeanRGB':np.mean([r['brightNeutralProxy']['meanRGB'] for r in subset if r['brightNeutralProxy']],axis=0).round(3).tolist(),
        'brightNeutralProxyMedianLuma':float(np.median([r['brightNeutralProxy']['medianLuma'] for r in subset if r['brightNeutralProxy']])),
        'brightNeutralProxyMeanRedMinusBlue':float(np.mean([r['brightNeutralProxy']['meanRedMinusBlue'] for r in subset if r['brightNeutralProxy']])),
        'maxOpaqueWhiteClipPercent':float(max(r['opaqueWhiteClipPercent'] for r in subset))}
(OUT/'direct-candidate-metrics.json').write_text(json.dumps({'input':str(RDIR),'settings':rmanifest['settings'],
    'finishSettings':rmanifest.get('finishSettings'),'palette':palette,
    'method':'Opaquealpha>=250,strongteamR>=224. Brightneutralproxy=maskR<=32,luma>=130,saturation<=.30; includes Swordsmanmetal,not exactsemantic cloth segmentation. sRGBbyte Rec709luma/chroma. Correcteddirection native=(3-d)%8.',
    'summary':summary,'frames':rows},indent=2))

font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14)
title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',20)
small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',12)
dirs=[0,2,3,6];modes=['neutral','red','blue','yellow']
cellw,cellh,top=320,286,80
sheet=Image.new('RGB',(cellw*4,cellh*4+top),(104,110,89));draw=ImageDraw.Draw(sheet)
draw.text((12,10),'Native Swordsman / final Ranger: matched directions and game-relative scale',font=title,fill='white')
draw.text((12,39),'2x native scale:64PPU vs82PPU. Packed alpha fixed; no outline; gamma1 / saturation1.1 / sharpening0.45.',font=small,fill='white')
draw.text((12,58),'Rows: neutral, native red, native blue, native yellow. Lighting/cloth differ; position and scale are preserved.',font=small,fill='white')
for row,color in enumerate(modes):
    for col,d in enumerate(dirs):
        x,y=col*cellw,top+row*cellh
        draw.text((x+7,y+7),f'{color}: native{(3-d)%8} / Ranger{d}',font=font,fill='white')
        for slot,(kind,name,folder,record) in enumerate(pair(d)):
            a,m=read(kind,name,folder,record);im=Image.fromarray(tint(a,m,color))
            ppu=record['pixels_per_unit'] if kind=='Ranger' else record['ppu']
            pivot=record['ground_pivot'] if kind=='Ranger' else [record['pivot']['x'],record['pivot']['y']]
            scale=128/ppu
            resized=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
            bounds=resized.getchannel('A').getbbox();visible=resized.crop(bounds)
            gx=x+(85 if slot==0 else 236);gy=y+220
            px=round(gx-pivot[0]*resized.width+bounds[0]);py=round(gy-(1-pivot[1])*resized.height+bounds[1])
            assert px>=x and px+visible.width<=x+cellw and py>=y+26 and py+visible.height<=y+cellh-18,(name,(px,py),visible.size)
            sheet.paste(visible,(px,py),visible)
            draw.text((x+(47 if slot==0 else 207),y+267),kind,font=small,fill='white')
sheet.save(OUT/'swordsman-vs-ranger.png')

# Compact user-facing reference strip; the exact same source pixels and palette.
strip=Image.new('RGB',(1200,380),(104,110,89));sd=ImageDraw.Draw(strip)
sd.text((14,12),'Swordsman / Ranger — offline native-palette preview',font=title,fill='white')
sd.text((14,41),'Matched front view;2x game-relative scale. No outline or extra comparison grade.',font=font,fill='white')
for column,color in enumerate(modes):
    x=column*300
    sd.text((x+14,75),color.capitalize(),font=font,fill='white')
    for slot,(kind,name,folder,record) in enumerate(pair(0)):
        a,m=read(kind,name,folder,record);im=Image.fromarray(tint(a,m,color))
        ppu=record['pixels_per_unit'] if kind=='Ranger' else record['ppu']
        pivot=record['ground_pivot'] if kind=='Ranger' else [record['pivot']['x'],record['pivot']['y']]
        scale=128/ppu
        enlarged=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
        bounds=enlarged.getchannel('A').getbbox();visible=enlarged.crop(bounds)
        gx=x+(78 if slot==0 else 221);gy=297
        px=round(gx-pivot[0]*enlarged.width+bounds[0]);py=round(gy-(1-pivot[1])*enlarged.height+bounds[1])
        assert px>=x and px+visible.width<=x+300 and py>=100 and py+visible.height<=350
        strip.paste(visible,(px,py),visible)
        sd.text((x+(40 if slot==0 else 193),358),kind,font=font,fill='white')
strip.save(OUT/'swordsman-ranger-team-strip.png')
print(json.dumps(summary,indent=2))
