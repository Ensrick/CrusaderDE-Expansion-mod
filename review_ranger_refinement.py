"""Compare the immutable vanilla reference and both Ranger render iterations."""
from pathlib import Path
import argparse,json
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,default=ROOT/'output/ranger-refined-frames')
args=p.parse_args()
new={f['key']:f for f in json.loads((args.input/'frames.json').read_text())['frames']}
old_dir=ROOT/'output/ranger-death-expanded-frames'
old={f['key']:f for f in json.loads((old_dir/'frames.json').read_text())['frames']}
native_dir=ROOT/'output/de-archer-ordered'
native={f['name']:f for f in json.loads((native_dir/'metadata.json').read_text())}
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
heading=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
sheet=Image.new('RGB',(1200,770),(116,120,89));draw=ImageDraw.Draw(sheet)
draw.text((16,12),'Ranger refinement: camera and world size preserved',font=heading,fill='white')
draw.text((16,44),'2x game-relative size. Rows: vanilla Archer / previous Ranger / new light, outline and projected shadow.',font=font,fill='white')
def paste(im,pivot,ppu,x,y):
    scale=2*64/ppu
    resized=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
    sheet.paste(resized,(round(x-pivot[0]*resized.width),round(y-(1-pivot[1])*resized.height)),resized)
for col,d in enumerate((0,1,2,3,5,7)):
    x=100+col*200
    key=f'walk_01_d{d:02d}_f00'
    name='body_archer-'+str((3-d)%8)
    f=native[name];im=Image.open(native_dir/(name+'.png')).convert('RGBA')
    paste(im,(f['pivot']['x'],f['pivot']['y']),64,x,278)
    f=old[key];paste(Image.open(old_dir/f['image']).convert('RGBA'),f['ground_pivot'],82,x,494)
    f=new[key];paste(Image.open(args.input/f['image']).convert('RGBA'),f['ground_pivot'],82,x,710)
    draw.text((x-72,735),f'Donor facing {d}',font=font,fill='white')
out=args.input/'comparison.png';sheet.save(out)
print(out)
