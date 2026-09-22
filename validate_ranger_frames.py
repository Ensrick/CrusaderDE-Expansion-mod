"""Validate finished donor renders and create a labeled diagnostic contact sheet."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
directory = ROOT/'output/ranger-frames'
manifest = json.loads((directory/'frames.json').read_text())
frames = manifest['frames']
size = manifest['camera']['resolution']
expected_per_direction = {'idle_01':1,'walk_01':8,'shoot_bow_01':8,'shoot_bow_end_01':2,'attack_front_01':8}
assert len(frames) == sum(expected_per_direction.values())*8, len(frames)
assert len({f['key'] for f in frames}) == len(frames)
checks = []
for frame in frames:
    with Image.open(directory/frame['image']) as image:
        assert image.mode == 'RGBA' and image.size == (size,size), frame['key']
        bounds = image.getchannel('A').getbbox()
        assert bounds and bounds[0] > 0 and bounds[1] > 0 and bounds[2] < size and bounds[3] < size, (frame['key'],bounds)
        assert image.getchannel('A').getextrema()[1] == 255, frame['key']
        with Image.open(directory/frame['mask']) as mask:
            assert mask.mode == 'RGBA' and mask.size == image.size
            assert mask.getchannel('A').tobytes() == image.getchannel('A').tobytes(), frame['key']
        checks.append({'key':frame['key'],'bounds':bounds})

cell_w, cell_h = size+20, size+35
sheet = Image.new('RGB',(cell_w*8,cell_h*4+85),(36,39,43))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
    title_font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
except OSError:
    font = title_font = ImageFont.load_default()
draw.text((16,10),'Ranger donor sprites — PROVISIONAL camera and lighting',font=title_font,fill='white')
draw.text((16,42),'30° orthographic elevation; 8 directions; real donor animation. Native frame mapping pending.',font=font,fill=(210,213,218))
selection = [('idle_01',0),('walk_01',2),('shoot_bow_01',6),('attack_front_01',4)]
for row,(clip,sample) in enumerate(selection):
    for direction in range(8):
        frame = next(f for f in frames if f['clip']==clip and f['direction']==direction and f['sample']==sample)
        x,y = direction*cell_w,row*cell_h+85
        with Image.open(directory/frame['image']) as image:
            sheet.paste(image,(x+10,y),image)
        draw.text((x+8,y+size+2),f'{clip} / D{direction}',font=font,fill=(235,237,240))
sheet.save(ROOT/'output/ranger-direction-contact-sheet.png')
report = {'frames':len(frames),'directions':8,'png_files':len(frames)*2,'size':[size,size],
          'alpha_and_mask_geometry_match':True,'no_clipped_or_empty_frames':True,'bounds':checks}
(directory/'validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='bounds'},indent=2))
