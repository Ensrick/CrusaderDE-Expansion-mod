"""Check packed texture geometry, pivots, coverage, mask channels and gait mapping."""
from pathlib import Path
import argparse,json,math
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,default=ROOT/'output/ranger-final-frames')
p.add_argument('--atlas',type=Path,default=ROOT/'output/ranger-atlas-final')
p.add_argument('--mapping',type=Path,default=ROOT/'output/color-detail-review/ranger-smooth-visual-mapping.json')
args=p.parse_args()
source_dir=args.input
atlas_dir=args.atlas
source=json.loads((source_dir/'frames.json').read_text())
frames={f['key']:f for f in source['frames']}
mapping=json.loads(args.mapping.read_text())['frames']
packed=json.loads((atlas_dir/'atlas.json').read_text())
alternate_hit_sample=source.get('animationTiming',{}).get('alternateMeleeHitSample',16)
assert packed.get('alternateMeleeHitSample',16)==alternate_hit_sample
assert alternate_hit_sample in (8,16)
if 'melee_smooth_alternate_d00_f00' in frames:
    assert math.isclose(frames[f'melee_smooth_alternate_d00_f{alternate_hit_sample:02d}']['seconds'],.5,abs_tol=1e-6)
assert len(mapping)==len(packed['frames'])
assert len(frames)==len(set(mapping.values()))
assert {f['name'] for f in packed['frames']}==mapping.keys()
assert set(mapping.values())==frames.keys()
assert source['settings']['cameraElevation']==30
assert source['settings']['pixelsPerWorld']==192/366
for index in range(128):
    assert mapping[f'body_archer-{index}']==f'walk_01_d{(3-index%8)%8:02d}_f{(index//8)%8:02d}'
if 'body_archer-3000' in mapping:
    assert len(mapping)==1392 and len(frames)==1232
    for track,base,count in (('melee_smooth_primary',3000,24),('melee_smooth_alternate',3200,24),('walk_smooth',3400,16)):
        for sample in range(count):
            for direction in range(8):
                key=f'{track}_d{(3-direction)%8:02d}_f{sample:02d}'
                assert mapping[f'body_archer-{base+sample*8+direction}']==key
atlas=Image.open(atlas_dir/'atlas.png').convert('RGBA')
mask_atlas=Image.open(atlas_dir/'atlas_m.png').convert('RGBA')
assert atlas.size==mask_atlas.size
assert atlas.getchannel('A').tobytes()==mask_atlas.getchannel('A').tobytes()
cached={}
for f in frames.values():
    if f['image'] not in cached:
        colour=Image.open(source_dir/f['image']).convert('RGBA')
        mask=Image.open(source_dir/f['mask']).convert('RGBA')
        assert colour.size==mask.size
        c,m=np.asarray(colour),np.asarray(mask)
        assert np.array_equal(c[:,:,3],m[:,:,3])
        visible=c[:,:,3]>0
        assert np.max(m[:,:,2])==0
        y=np.arange(colour.height)[:,None]
        ground=(1-f['ground_pivot'][1])*colour.height
        green=np.broadcast_to(np.clip(np.rint(189.84+(2.23457*64/82)*(y-ground)),0,255).astype(np.uint8),visible.shape)
        assert np.array_equal(m[:,:,1][visible],green[visible]),f['key']
        bounds=colour.getchannel('A').getbbox()
        assert bounds and 0<bounds[0]<bounds[2]<colour.width and 0<bounds[1]<bounds[3]<colour.height
        cached[f['image']]=(colour,mask,bounds)
for f in packed['frames']:
    assert f['pixelsPerUnit']==packed['pixelsPerUnit']==82
    assert f['sourceKey']==mapping[f['name']]
    original=frames[f['sourceKey']]
    colour,mask,bounds=cached[original['image']]
    x,y,w,h=(f['rect'][k] for k in ('x','y','w','h'))
    rect=(x,atlas.height-y-h,x+w,atlas.height-y)
    assert atlas.crop(rect).tobytes()==colour.crop(bounds).tobytes(),f['name']
    assert mask_atlas.crop(rect).tobytes()==mask.crop(bounds).tobytes(),f['name']
    pivot=original['ground_pivot']
    expected=((pivot[0]*colour.width-bounds[0])/w,(pivot[1]*colour.height-(colour.height-bounds[3]))/h)
    assert all(math.isclose(f['pivot'][axis],v,abs_tol=1e-8) for axis,v in zip(('x','y'),expected))
report=dict(privateAtlasEntries=len(mapping),semanticPoses=len(frames),uniqueRenderedImages=len(cached),atlasSize=list(atlas.size),
    alternateMeleeHitSample=alternate_hit_sample,alternateArtTimingMatchesAtlas=True,
    pixelsPerUnit=82,cameraElevation=30,clipping=False,colourMaskGeometryMatches=True,
    cutawayGreenMatchesMeasuredNative=True,teamTintRedOnly=True,exactAtlasPixelsAndPivots=True,
    walkDonorCyclesPerNativeCycle=2,
    smoothMeleePosesPerVariant=24 if 'body_archer-3000' in mapping else 0,
    smoothWalkPosesPerGait=16 if 'body_archer-3400' in mapping else 0,
    visualReview='Offline preview inspected; user in-game review remains necessary.')
(atlas_dir/'validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
