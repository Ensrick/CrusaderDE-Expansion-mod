from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
r=Path(r'C:/Users/danjo/source/repos/ranger-sprite-prototype')
im=Image.open(r/'source-assets/textures/characters/ranger/ranger.colour.dds').convert('RGB').resize((1024,1024),Image.Resampling.NEAREST)
d=ImageDraw.Draw(im);f=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
for v in range(0,256,16):
 d.line((v*4,0,v*4,1024),fill=(60,110,140),width=1);d.line((0,v*4,1024,v*4),fill=(60,110,140),width=1)
 d.text((v*4+2,2),str(v),fill='yellow',font=f);d.text((2,v*4+2),str(v),fill='yellow',font=f)
im.save(r/'output/team-color-audit/proposals/source-grid.png')
