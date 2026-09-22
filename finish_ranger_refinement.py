"""Finish actual donor renders and rasterize measured DE shadows/cutaway masks."""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageOps
from ranger_body_finish import finish_body
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,default=ROOT/'output/ranger-final-raw')
p.add_argument('--output',type=Path,default=ROOT/'output/ranger-final-frames')
p.add_argument('--update-icon',action='store_true',help='Refresh the private catalog icon from the finished standing donor frame')
p.add_argument('--style', choices=('outline-v1','colour-v2'), default='colour-v2')
p.add_argument('--midtone-gamma', type=float, default=1)
p.add_argument('--saturation', type=float, default=1.1)
p.add_argument('--sharp-amount', type=float, default=.8)
p.add_argument('--keys', nargs='+', help='Bounded preview of selected semantic poses')
args=p.parse_args()
assert 0 < args.midtone_gamma <= 1 and 1 <= args.saturation <= 2 and 0 <= args.sharp_amount <= 2
args.output.mkdir(parents=True,exist_ok=True)
manifest=json.loads((args.input/'frames.json').read_text())
cfg=manifest['settings'];report=[]
manifest['finishSettings']=dict(style=args.style,outline=args.style=='outline-v1',
    midtoneGamma=args.midtone_gamma,saturation=args.saturation,sharpAmount=args.sharp_amount,
    sharpenRadius=.7,sharpenThreshold=2/255,sharpenMaxDelta=8/255,sharpenInteriorOnly=True)
if args.style=='colour-v2':
    cfg['outlineRadius']=0;cfg['outlineAlpha']=0
if args.keys:
    manifest['frames']=[f for f in manifest['frames'] if f['key'] in args.keys]
    assert {f['key'] for f in manifest['frames']}==set(args.keys)
clipped=[]
finished=[]
for f in manifest['frames']:
    source=Image.open(args.input/f['image']).convert('RGBA')
    mask_source=Image.open(args.input/f['mask']).convert('RGBA')
    assert source.size==mask_source.size
    alpha=source.getchannel('A')
    w,h=source.size
    # A filled union, never multiple translucent overlapping triangles.
    shadow=Image.new('L',(w*3,h*3));draw=ImageDraw.Draw(shadow)
    for tri in json.loads((args.input/f['shadowGeometry']).read_text()):
        draw.polygon([(round(x*3),round(y*3)) for x,y in tri],fill=255)
    shadow=shadow.resize((w,h),Image.Resampling.LANCZOS)
    shadow=shadow.point(lambda x:round(x*cfg['shadowAlpha']/255))
    layer=Image.new('RGBA',(w,h),(0,0,0,0));layer.putalpha(shadow)
    if args.style=='outline-v1':
        outline=Image.new('RGBA',(w,h),tuple(cfg['outlineRGB'])+(0,))
        outline.putalpha(alpha.filter(ImageFilter.MaxFilter(3)).point(lambda x:round(x*cfg['outlineAlpha'])))
        combined=Image.alpha_composite(Image.alpha_composite(layer,outline),source)
    else:
        source=finish_body(source,midtone_gamma=args.midtone_gamma,saturation=args.saturation,sharp_amount=args.sharp_amount)
        assert source.getchannel('A').tobytes()==alpha.tobytes()
        combined=Image.alpha_composite(layer,source)
    out_alpha=combined.getchannel('A')
    # R alone is team tint. G is a screen-height gradient in native pixels;
    # setting it to tint or zero breaks the game's wall/feet cutaway shader.
    pixels=np.zeros((h,w,4),dtype=np.uint8)
    contribution=np.asarray(alpha,dtype=float)/np.maximum(np.asarray(out_alpha,dtype=float),1)
    pixels[:,:,0]=np.rint(np.asarray(mask_source)[:,:,0]*contribution).astype(np.uint8)
    rows=np.arange(h)[:,None]
    ground_y=(1-f['ground_pivot'][1])*h
    pixels[:,:,1]=np.clip(np.rint(cfg['maskGreenIntercept']+cfg['maskGreenSlope']*(rows-ground_y)),0,255).astype(np.uint8)
    pixels[:,:,3]=np.asarray(out_alpha)
    pixels[np.asarray(out_alpha)==0,:]=0
    mask=Image.fromarray(pixels)
    bounds=out_alpha.getbbox()
    # Content, INCLUDING the projected ground shadow, must not reach the canvas border or a
    # clipped silhouette gets baked into the atlas. Collect every offender instead of dying on
    # the first: enlarging the bow pushed a whole set of poses over the edge at once, and fixing
    # them one render at a time would be needlessly slow.
    if not (bounds and bounds[0]>0 and bounds[1]>0 and bounds[2]<w and bounds[3]<h):
        clipped.append(dict(key=f['key'],clip=f.get('clip'),canvas=[w,h],bounds=list(bounds or []),
                            bodyBounds=list(alpha.getbbox() or []),shadowBounds=list(shadow.getbbox() or [])))
    assert combined.getchannel('A').tobytes()==mask.getchannel('A').tobytes()
    item=dict(f,image=f['key']+'.png',mask=f['key']+'_m.png')
    combined.save(args.output/item['image']);mask.save(args.output/item['mask'])
    finished.append(item)
    report.append(dict(key=f['key'],bounds=bounds,bodyBounds=alpha.getbbox(),shadowBounds=shadow.getbbox(),shadowAlphaMax=shadow.getextrema()[1]))
manifest['frames']=finished
manifest['limitations']=[
    'Camera 30 degrees and PPU82 retained from user-approved in-game prototype.',
    'Body-only color/detail grading is a new visual candidate; require user in-game review.',
    'User-approved near-overhead posed-mesh shadow is preserved independently of body grading.',
    'Mask R comes from inverted donor texture alpha; G follows measured native screen-height gradient.',
    'Standing idle substitutes for unavailable donor crouch; angled shots may use explicitly documented pose approximations.']
(args.output/'frames.json').write_text(json.dumps(manifest,indent=2))
(args.output/'validation.json').write_text(json.dumps(dict(frames=len(report),noClipping=not clipped,matchingAlpha=True,clipped=clipped,checks=report),indent=2))
if clipped:
    (args.output/'clipping.json').write_text(json.dumps([c['key'] for c in clipped],indent=1))
    print(f'RANGER_REFINED_CLIPPED {len(clipped)} frames reach the canvas border:')
    for c in sorted(clipped,key=lambda c:c['key'])[:40]:
        print(f"  {c['key']:34} canvas={c['canvas'][0]} bounds={c['bounds']} shadow={c['shadowBounds']}")
    print('Re-render these with a larger --canvas-size; never shrink the model.')
    raise SystemExit(2)
if args.update_icon:
    frame=next(f for f in manifest['frames'] if f['key']=='rest_feedback_d00_f00')
    artwork=Image.open(args.output/frame['image']).convert('RGBA')
    artwork=artwork.crop(artwork.getchannel('A').getbbox())
    thumbnail=ImageOps.contain(artwork,(88,88),Image.Resampling.LANCZOS)
    icon=Image.new('RGBA',(96,96))
    icon.alpha_composite(thumbnail,((96-thumbnail.width)//2,(96-thumbnail.height)//2))
    icon.save(ROOT/'ui-research/Assets/ranger-icon.png')
print('RANGER_REFINED_FINISHED',len(report))
