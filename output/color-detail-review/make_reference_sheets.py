"""Analytical contact sheets of extracted native assets; preserves game-relative scale."""
from pathlib import Path
import json,math
from PIL import Image,ImageDraw,ImageFont
import numpy as np
OUT=Path(__file__).resolve().parent
DIR=OUT/'native-military'
meta=json.loads((OUT/'native-military-metadata.json').read_text())
records={r['name']:r for r in meta['sprites']}
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
heading=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',13)
palette={'red':(.8,.109,.219),'blue':(.058,.572,.831),'yellow':(1,.823,.137)}

def view(name,mode):
    im=Image.open(DIR/(name+'.png')).convert('RGBA')
    mask=np.asarray(Image.open(DIR/(name+'_m.png')).convert('RGBA'))
    a=np.asarray(im).copy()
    if mode=='maskR': a[:,:,:3]=mask[:,:,0,None]
    elif mode in palette:
        r=mask[:,:,0,None].astype(float)/255
        a[:,:,:3]=np.rint(a[:,:,:3].astype(float)*((1-r)+r*np.array(palette[mode]))).clip(0,255).astype(np.uint8)
    return Image.fromarray(a)

def geometry(names,scale):
    widths=[];above=[];below=[]
    for name in names:
        im=Image.open(DIR/(name+'.png'));r=records[name];s=scale*64/r['ppu']
        widths.append(im.width*s);above.append(im.height*(1-r['pivot']['y'])*s);below.append(im.height*r['pivot']['y']*s)
    return math.ceil(max(widths))+26,math.ceil(max(above))+12,math.ceil(max(below))+16

def paste(sheet,im,name,gx,gy,scale):
    r=records[name];s=scale*64/r['ppu'];out=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.NEAREST)
    x=round(gx-r['pivot']['x']*out.width);y=round(gy-(1-r['pivot']['y'])*out.height)
    assert x>=0 and y>=0 and x+out.width<=sheet.width and y+out.height<=sheet.height,(name,(x,y),out.size,sheet.size)
    sheet.paste(out,(x,y),out)

categories=[('european',meta['groups'][:11]),('arabian',meta['groups'][11:20]),
    ('additional-troops',meta['groups'][20:31]),('lords',meta['groups'][31:39]),('siege',meta['groups'][39:])]
outputs=[]
for title,groups in categories:
    names=[f'{group}-{f}' for group in groups for f in [0,3]]
    scale=2
    vieww,above,below=geometry(names,scale)
    # Off-center pivots can extend farther to one side than half the image width.
    side=0
    for name in names:
        im=Image.open(DIR/(name+'.png'));r=records[name]
        side=max(side,im.width*scale*max(r['pivot']['x'],1-r['pivot']['x']))
    vieww=max(vieww,math.ceil(side*2)+24)
    cellw=vieww*2;cellh=above+below+65;cols=3;rows=math.ceil(len(groups)/cols);top=76
    for mode,label in [('color','Original neutral and native-red tint'),('mask','Actual red team-mask channel')]:
        sheet=Image.new('RGB',(cellw*cols,rows*cellh+top),(91,98,78));d=ImageDraw.Draw(sheet)
        d.text((14,10),f'Crusader DE {title}: {label}',font=heading,fill='white')
        d.text((14,42),'2x game-relative scale; native ground pivots. Left facing0 / right facing3. No character rescaling.',font=font,fill='white')
        for index,group in enumerate(groups):
            x=(index%cols)*cellw;y=(index//cols)*cellh+top
            d.text((x+10,y+7),group.replace('body_',''),font=font,fill='white')
            for column,facing in enumerate([0,3]):
                name=f'{group}-{facing}';kind='maskR' if mode=='mask' else ('neutral' if column==0 else 'red')
                gx=x+vieww*(column+.5);gy=y+36+above
                paste(sheet,view(name,kind),name,gx,gy,scale)
                d.text((x+column*vieww+8,y+cellh-20),f'{facing}: {kind}',font=small,fill='white')
        name=f'native-{title}-{mode}.png';sheet.save(OUT/name);outputs.append(name)

names=[f'body_swordsman-{i}' for i in range(8)]
scale=3
vieww,above,below=geometry(names,scale)
side=max(Image.open(DIR/(name+'.png')).width*scale*max(records[name]['pivot']['x'],1-records[name]['pivot']['x']) for name in names)
vieww=max(vieww,math.ceil(side*2)+28);cellh=above+below+38;top=86
modes=['neutral','red','blue','yellow','maskR']
sheet=Image.new('RGB',(8*vieww,5*cellh+top),(99,105,87));d=ImageDraw.Draw(sheet)
d.text((12,10),'Actual DE Swordsman: white cloth, preserved metal/leather, and team-colored cross',font=heading,fill='white')
d.text((12,42),'3x source pixels / all8facings. Rows: neutral, native red, native blue, native yellow, mask red only.',font=font,fill='white')
for row,mode in enumerate(modes):
    for col,name in enumerate(names):
        y=top+row*cellh;x=col*vieww
        d.text((x+8,y+4),f'{mode} / facing{col}',font=font,fill='white')
        paste(sheet,view(name,mode),name,x+vieww/2,y+30+above,scale)
name='swordsman-eight-facings-team-cross.png';sheet.save(OUT/name);outputs.append(name)

# Make strict JSON even for unmarked siege sprites, whose team-luma is undefined.
summary=json.loads((OUT/'native-military-summary.json').read_text())
for row in summary:
    if isinstance(row['teamLumaMedianAcrossFacings'],float) and not math.isfinite(row['teamLumaMedianAcrossFacings']):row['teamLumaMedianAcrossFacings']=None
(OUT/'native-military-summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
(OUT/'contact-sheets.json').write_text(json.dumps({'images':outputs,'palette':palette,
    'tintMethod':'CPU illustration of locally audited shader: RGB*((1-maskR)+maskR*vertexTeamRGB); no cutaway. Not an in-game screenshot.'},indent=2))
print(json.dumps({'groups':len(meta['groups']),'sprites':len(records),'sheets':outputs},indent=2))
