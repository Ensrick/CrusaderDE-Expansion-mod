"""Pack semantic renders or an explicit native-name mapping into sprite atlases.

Default names are ranger-<semantic key>, which deliberately do not override any
native group. Optional mapping JSON is {"frames":{"body_archer-0":"idle_01_d00_f00"}}.
The caller must obtain actual animation/direction mapping from DE before using it.
No game directories are written by this script.
"""
from pathlib import Path
import argparse
import json
import math
from PIL import Image

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--input', type=Path, default=ROOT/'output/ranger-frames')
parser.add_argument('--output', type=Path, default=ROOT/'output/ranger-atlas-semantic')
parser.add_argument('--mapping', type=Path)
parser.add_argument('--pixels-per-unit', type=float, default=64)
args = parser.parse_args()
if not math.isfinite(args.pixels_per_unit) or args.pixels_per_unit <= 0:
    raise ValueError('Pixels per unit must be finite and positive')
manifest = json.loads((args.input/'frames.json').read_text())
lookup = {frame['key']:frame for frame in manifest['frames']}

# The two alternate art schedules have identical names/counts. Carry timing only
# after checking actual rendered timestamps; filenames alone cannot distinguish
# cached legacy hit16 poses from resampled hit8 poses.
timing = manifest.get('animationTiming', {})
if not isinstance(timing, dict):
    raise ValueError('Manifest animationTiming must be an object')
alternate_hit_sample = timing.get('alternateMeleeHitSample', 16)
if type(alternate_hit_sample) is not int or alternate_hit_sample not in (8, 16):
    raise ValueError('alternateMeleeHitSample must be8 or16')
alternate_prefix = 'melee_smooth_alternate_d'
alternate_frames = [frame for key, frame in lookup.items() if key.startswith(alternate_prefix)]
if alternate_frames or 'alternateMeleeHitSample' in timing:
    front = [lookup.get(f'melee_smooth_alternate_d00_f{index:02d}') for index in range(24)]
    if any(frame is None for frame in front):
        raise ValueError('Alternate timing requires the actual complete24-sample direction00 track')
    if any(frame.get('sample') != index or frame.get('direction') != 0 for index, frame in enumerate(front)):
        raise ValueError('Alternate direction00 keys do not match their actual sample/direction metadata')
    duration, hit_seconds = 1.1666667461395264, .5
    expected_times = [hit_seconds * index / alternate_hit_sample if index <= alternate_hit_sample else
                      hit_seconds + (duration - hit_seconds) * (index - alternate_hit_sample) / (23 - alternate_hit_sample)
                      for index in range(24)]
    for frame in alternate_frames:
        index = frame.get('sample')
        seconds = frame.get('seconds')
        if type(index) is not int or not 0 <= index < 24 or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
            raise ValueError(f'Invalid alternate render timestamp: {frame["key"]}')
        if frame.get('sourceClip') != 'attack_front_02' or not math.isclose(seconds, expected_times[index], rel_tol=0, abs_tol=1e-6):
            raise ValueError(f'Alternate render {frame["key"]} has source time{seconds}; '
                             f'expected{expected_times[index]} for hitSample{alternate_hit_sample}')
    if not math.isclose(front[alternate_hit_sample]['seconds'], hit_seconds, rel_tol=0, abs_tol=1e-6):
        raise ValueError('Actual direction00 alternate hit pose is not source0.5seconds')
mapping = json.loads(args.mapping.read_text())['frames'] if args.mapping else {'ranger-'+key:key for key in lookup}
if not mapping:
    raise ValueError('Empty frame mapping')
if not set(mapping.values()) <= lookup.keys():
    raise ValueError('Mapping references missing semantic frames')

width, padding = 2048, 2
images = {}
for key in sorted(set(mapping.values())):
    frame = lookup[key]
    image = Image.open(args.input/frame['image']).convert('RGBA')
    bounds = image.getchannel('A').getbbox()
    if bounds is None:
        raise ValueError(f'Empty frame {key}')
    mask = Image.open(args.input/frame['mask']).convert('RGBA') if frame['mask'] else Image.new('RGBA',image.size)
    if mask.size != image.size:
        raise ValueError('Mask shape mismatch')
    images[key] = {'image':image.crop(bounds),'mask':mask.crop(bounds),'bounds':bounds,'original_size':image.size}

x,y,row_h = padding,padding,0
for key in sorted(images, key=lambda key:(-images[key]['image'].height,key)):
    item = images[key]
    image = item['image']
    if image.width+2*padding > width:
        raise ValueError('Frame wider than atlas')
    if x+image.width+padding > width:
        x=padding
        y+=row_h+padding
        row_h=0
    item['x'],item['top'] = x,y
    row_h=max(row_h,image.height)
    x+=image.width+padding
height=2**math.ceil(math.log2(y+row_h+padding))
atlas=Image.new('RGBA',(width,height))
mask_atlas=Image.new('RGBA',(width,height))
for item in images.values():
    atlas.paste(item['image'],(item['x'],item['top']))
    mask_atlas.paste(item['mask'],(item['x'],item['top']))
frames=[]
for target,key in mapping.items():
    item=images[key]
    original_w,original_h=item['original_size']
    left,top,right,bottom=item['bounds']
    image=item['image']
    pivot=lookup[key]['ground_pivot']
    frames.append({'name':target,'sourceKey':key,
        'rect':{'x':item['x'],'y':height-item['top']-image.height,'w':image.width,'h':image.height},
        'pivot':{'x':(pivot[0]*original_w-left)/image.width,
                 'y':(pivot[1]*original_h-(original_h-bottom))/image.height},'pixelsPerUnit':args.pixels_per_unit})
args.output.mkdir(parents=True,exist_ok=True)
atlas.save(args.output/'atlas.png')
mask_atlas.save(args.output/'atlas_m.png')
(args.output/'atlas.json').write_text(json.dumps({'pixelsPerUnit':args.pixels_per_unit,'provisional':True,
    'nativeMappingProvided':bool(args.mapping),'alternateMeleeHitSample':alternate_hit_sample,'frames':frames},indent=2))
print(json.dumps({'frames':len(frames),'unique_images':len(images),'size':[width,height],
                  'output':str(args.output),'native_mapping_provided':bool(args.mapping),
                  'alternateMeleeHitSample':alternate_hit_sample}))
