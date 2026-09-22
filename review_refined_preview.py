"""Read-only visual QA at the same world scale as native sprites."""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,default=ROOT/'output/ranger-colour-frames')
p.add_argument('--raw',type=Path,default=ROOT/'output/ranger-colour-raw')
p.add_argument('--output',type=Path,default=ROOT/'output/ranger-colour-action-review')
args=p.parse_args()
source=args.input
raw=args.raw
out=args.output;out.mkdir(exist_ok=True)
manifest=json.loads((source/'frames.json').read_text())
raw_frames={f['key']:f for f in json.loads((raw/'frames.json').read_text())['frames']}
manifest['frames']=[f for f in manifest['frames'] if
    (f['clip']=='walk_01' and f['sample']==0) or
    (f['clip']=='death_native' and f['direction']==3 and f['sample'] in (0,12,23)) or
    (f['clip']=='aim_native' and f['direction'] in (1,3,5,7)) or
    ('melee' in f['clip'] and f['direction']==3 and f['sample'] in (0,3)) or
    ('rest' in f['clip'] and f['sample']==0)]
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',13)
heading=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',19)
native=ROOT/'output/vanilla-style-reference'
metadata={x['name']:x for x in json.loads((native/'extracted-metadata.json').read_text())}
records=[]
for f in manifest['frames']:
    im=Image.open(source/f['image']).convert('RGBA');a=np.asarray(im)
    beauty=np.asarray(Image.open(raw/raw_frames[f['key']]['image']).convert('RGBA'))
    opaque=beauty[:,:,3]>=250
    record={'key':f['key'],'ppu':82,'groundPivot':f['ground_pivot'],
      'bodyOpaquePixels':int(opaque.sum()),
      'allChannelsAtLeast254':int((opaque&(beauty[:,:,:3].min(axis=2)>=254)).sum()),
      'anyChannelAtLeast254':int((opaque&(beauty[:,:,:3].max(axis=2)>=254)).sum()),
      'bounds':im.getchannel('A').getbbox()}
    records.append(record)

def sheet(frames,natives,path):
    # Native64PPU shown2x; donor82PPU shown128/82x. Fixed world anchor in each cell.
    items=[('ranger',f) for f in frames]+[('native',n) for n in natives]
    cw,ch,top,cols=400,370,66,4
    result=Image.new('RGB',(cw*cols,top+ch*((len(items)+cols-1)//cols)),(95,103,84))
    draw=ImageDraw.Draw(result)
    draw.text((12,8),'Ranger lighting/detail candidate and native Archer — equal game-relative scale',font=heading,fill='white')
    draw.text((12,36),'Native: 2x at64PPU. Ranger:128/82x. Cyan crosses mark the unchanged ground anchor.',font=font,fill='white')
    for i,(kind,item) in enumerate(items):
        col,row=i%cols,i//cols;x,y=col*cw,top+row*ch
        layer=Image.new('RGBA',(cw,ch),(0,0,0,0));ground=(cw//3,265)
        if kind=='ranger':
            im=Image.open(source/item['image']).convert('RGBA');pivot=item['ground_pivot'];scale=128/82
            name=item['key'];label='Ranger '+name.replace('_feedback','').replace('_native','')
        else:
            im=Image.open(native/(item+'.png')).convert('RGBA');m=metadata[item];pivot=(m['pivot']['x'],m['pivot']['y']);scale=2
            label='Native '+item
        resized=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.NEAREST)
        anchor=(pivot[0]*im.width*scale,(1-pivot[1])*im.height*scale)
        bounds=im.getchannel('A').getbbox()
        display_bounds=[ground[0]+bounds[0]*scale-anchor[0],ground[1]+bounds[1]*scale-anchor[1],
                        ground[0]+bounds[2]*scale-anchor[0],ground[1]+bounds[3]*scale-anchor[1]]
        assert display_bounds[0]>0 and display_bounds[1]>25 and display_bounds[2]<cw and display_bounds[3]<ch,(label,display_bounds)
        layer.alpha_composite(resized,(round(ground[0]-anchor[0]),round(ground[1]-anchor[1])))
        result.paste(layer,(x,y),layer)
        draw.text((x+8,y+6),label,font=font,fill='white')
        gx,gy=x+ground[0],y+ground[1]
        draw.line((gx-4,gy,gx+4,gy),fill=(70,230,250),width=1);draw.line((gx,gy-4,gx,gy+4),fill=(70,230,250),width=1)
        draw.line((x,y+ch-1,x+cw,y+ch-1),fill=(125,132,113))
    result.save(path)

sheet([f for f in manifest['frames'] if not f['key'].startswith('walk_')],
      ['body_archer-259','body_archer-387','body_archer-1363','body_archer-688'],out/'aim-melee-death-comparison.png')
sheet([f for f in manifest['frames'] if f['key'].startswith('walk_')],
      ['body_archer-'+str(i) for i in range(8)],out/'walk-comparison.png')
(out/'measurements.json').write_text(json.dumps({'frames':records,'display':'equal game-relative scale, fixed ground pivots'},indent=2))
print('REVIEW_READY',len(records),out)
