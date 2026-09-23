"""Make a compact review sheet from the offline UV and projection diagnostics."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

here=Path(__file__).resolve().parents[2]/'output/shc2-men-at-arms/uv-guide-v1'
canvas=Image.new('RGB',(1920,1510),(31,34,38))
draw=ImageDraw.Draw(canvas)
font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',27)
small=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',20)
draw.text((24,10),'SC2 Man-at-Arms: high-model semantic UV guide',font=font,fill='white')

def panel(path,xy,wh,label):
    pic=Image.open(here/path).convert('RGB').resize(wh,Image.Resampling.LANCZOS)
    canvas.paste(pic,xy)
    draw.rectangle((xy[0]-1,xy[1]-1,xy[0]+wh[0],xy[1]+wh[1]),outline=(105,111,117),width=2)
    draw.text((xy[0]+4,xy[1]-30),label,font=small,fill=(232,234,236))

panel('torso-face-uv-overlay.png',(24,95),(740,740),'Tunic UV: front red; back blue; edge yellow')
panel('clothing-island-overlay.png',(790,95),(740,740),'Sleeves cyan/blue; trousers purple/pink; tunic yellow')
panel('front-tunic-texture-projection.png',(1555,95),(340,453),'Actual front tunic texture, bound pose')
panel('view-from-minus-y.png',(70,900),(570,570),'Front (-Y), flat UV-triangle preview')
panel('view-from-plus-y.png',(715,900),(570,570),'Back (+Y), flat UV-triangle preview')
draw.text((1360,948),'Separate texture islands:',font=small,fill='white')
for n,line in enumerate([
    'Tunic front/back: no large overlap',
    'Sleeve 1 and 2: unique UVs',
    'Trouser leg 1 and 2: unique UVs',
    'Boots, gloves, face: separate UVs',
    'Cross can be confined to front UV.',
    'Chest laces cross the center line.',
]):draw.text((1360,990+n*42),line,font=small,fill=(214,217,221))
canvas.save(here/'semantic-uv-contact.png')
print(here/'semantic-uv-contact.png')
