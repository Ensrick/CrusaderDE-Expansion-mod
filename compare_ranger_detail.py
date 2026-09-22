"""Inspect body render candidates at fixed game-relative scale."""
from pathlib import Path
import argparse,json
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
args=p.parse_args()
old_dir=ROOT/'output/ranger-direct-preview'
old={f['key']:f for f in json.loads((old_dir/'frames.json').read_text())['frames']}
new={f['key']:f for f in json.loads((args.input/'frames.json').read_text())['frames']}
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
sheet=Image.new('RGB',(800,560),(116,120,89));draw=ImageDraw.Draw(sheet)
for row,(directory,frames,label) in enumerate(((old_dir,old,'Rejected soft/cream candidate'),(args.input,new,'Detail experiment — same camera and body size'))):
    draw.text((16,row*270+8),label,font=font,fill='white')
    for col,d in enumerate((0,2,3,6)):
        f=frames[f'walk_01_d{d:02d}_f00']
        im=Image.open(directory/f['image']).convert('RGBA')
        s=128/82;im=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.NEAREST)
        pivot=f['ground_pivot'];x=100+col*200;y=245+row*270
        sheet.paste(im,(round(x-pivot[0]*im.width),round(y-(1-pivot[1])*im.height)),im)
args.output.parent.mkdir(parents=True,exist_ok=True);sheet.save(args.output)
print(args.output)
