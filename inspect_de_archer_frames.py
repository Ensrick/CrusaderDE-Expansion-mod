"""Read-only DE sprite extraction and ordered contact sheets for frame mapping."""
from pathlib import Path
import sys
import re
import json
import argparse

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
import UnityPy
from PIL import Image, ImageDraw, ImageFont

parser=argparse.ArgumentParser()
parser.add_argument('--extract',action='store_true')
parser.add_argument('--start',type=int,default=0)
parser.add_argument('--end',type=int,default=256)
parser.add_argument('--stride',type=int,default=1)
parser.add_argument('--columns',type=int,default=16)
args=parser.parse_args()
directory=ROOT/'output/de-archer-ordered'
directory.mkdir(exist_ok=True)
if args.extract:
    path=Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/resources.assets')
    env=UnityPy.load(str(path))
    frames=[]
    for obj in env.objects:
        if obj.type.name!='Sprite': continue
        sprite=obj.read()
        match=re.fullmatch(r'body_archer-(\d+)(x?)',sprite.m_Name)
        if not match: continue
        if not (directory/(sprite.m_Name+'.png')).exists():
            sprite.image.save(directory/(sprite.m_Name+'.png'))
        raw=obj.read_typetree()
        frames.append({'name':sprite.m_Name,'index':int(match[1]),'alt':bool(match[2]),
                       'rect':raw['m_Rect'],'pivot':raw['m_Pivot'],'ppu':raw['m_PixelsToUnits']})
    frames.sort(key=lambda f:(f['alt'],f['index']))
    (directory/'metadata.json').write_text(json.dumps(frames,indent=2))
    print('EXTRACTED',len(frames),flush=True)

indices=list(range(args.start,args.end,args.stride))
cell_w,cell_h=160,190
rows=(len(indices)+args.columns-1)//args.columns
sheet=Image.new('RGB',(args.columns*cell_w,rows*cell_h+50),(40,43,48))
draw=ImageDraw.Draw(sheet)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',16)
draw.text((8,10),f'Original DE body_archer — indices {args.start}..{args.end-1}, stride {args.stride}',font=font,fill='white')
for slot,index in enumerate(indices):
    x=(slot%args.columns)*cell_w
    y=(slot//args.columns)*cell_h+50
    path=directory/f'body_archer-{index}.png'
    if path.exists():
        with Image.open(path) as im:
            sheet.paste(im,(x+(cell_w-im.width)//2,y+160-im.height),im)
    draw.text((x+5,y+164),str(index),font=font,fill='white')
output=directory/f'sheet-{args.start}-{args.end}-s{args.stride}.png'
sheet.save(output)
print(output,flush=True)
