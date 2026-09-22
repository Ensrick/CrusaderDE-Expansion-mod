"""Offline shader-equation previews of deterministic Ranger lighting candidates."""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--label',default='Brighter lighting, color and interior detail; no outline')
args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
old_dir=ROOT/'output/ranger-refined-frames'
old={f['key']:f for f in json.loads((old_dir/'frames.json').read_text())['frames']}
new={f['key']:f for f in json.loads((args.input/'frames.json').read_text())['frames']}
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
title=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',23)
facings=(0,1,2,3,5,7)
def paste(sheet,im,pivot,x,y,ppu=82):
    scale=2*64/ppu
    resized=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
    sheet.paste(resized,(round(x-pivot[0]*resized.width),round(y-(1-pivot[1])*resized.height)),resized)

sheet=Image.new('RGB',(1200,570),(116,120,89));d=ImageDraw.Draw(sheet)
d.text((16,10),'Ranger: approved camera, scale and ground shadow',font=title,fill='white')
for row,(directory,frames,label) in enumerate(((old_dir,old,'Previous installed lighting + outline'),(args.input,new,args.label))):
    d.text((16,49+row*255),label,font=font,fill='white')
    for col,facing in enumerate(facings):
        f=frames[f'walk_01_d{facing:02d}_f00']
        paste(sheet,Image.open(directory/f['image']).convert('RGBA'),f['ground_pivot'],100+200*col,285+row*255)
sheet.save(args.output/'lighting-comparison.png')

# Actual installed palette; runtime remapping is applied by the game, not here.
native_palette=json.loads((ROOT/'output/team-color-audit/native-palette.json').read_text())['colours']
palette={name:tuple(native_palette[index]['rgb']) for name,index in (('Red',1),('Blue',2),('Yellow',4),('Green',8))}
sheet=Image.new('RGB',(1200,1060),(116,120,89));d=ImageDraw.Draw(sheet)
d.text((16,10),'Team-color response: neutral / red / blue / yellow / green',font=title,fill='white')
d.text((16,42),'Offline shader simulation with the installed DE palette; not captured game output.',font=font,fill='white')
for row,(label,tint) in enumerate({'Neutral':(1,1,1),**palette}.items()):
    d.text((16,80+row*194),label,font=font,fill='white')
    for col,facing in enumerate(facings):
        f=new[f'walk_01_d{facing:02d}_f00']
        color=np.asarray(Image.open(args.input/f['image']).convert('RGBA')).copy()
        red=np.asarray(Image.open(args.input/f['mask']))[:,:,0].astype(float)/255
        color[:,:,:3]=np.rint(color[:,:,:3]*(1-red[:,:,None]+red[:,:,None]*tint)).astype(np.uint8)
        paste(sheet,Image.fromarray(color),f['ground_pivot'],100+200*col,264+row*194)
sheet.save(args.output/'team-colors.png')
print(args.output)
