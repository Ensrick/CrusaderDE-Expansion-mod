"""Check native-plan renders and packed atlas; produce a diagnostic contact sheet."""
from pathlib import Path
import argparse
import json
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--atlas', action='store_true')
args = parser.parse_args()
directory = ROOT/'output/ranger-expansion-renders'
manifest = json.loads((directory/'frames.json').read_text())
plan = json.loads((ROOT/'output/ranger-native-expansion-plan.json').read_text())
lookup = {frame['key']: frame for frame in manifest['frames']}
size = manifest['camera']['resolution']
expected = {}
for track in plan['tracks']:
    for direction in track.get('directions', range(8)):
        for sample, source in enumerate(track['samples']):
            expected[f"{track['key']}_d{direction:02d}_f{sample:02d}"] = source
assert len(lookup) == len(manifest['frames']) == 280
assert lookup.keys() == expected.keys()
checks = []
for key, frame in lookup.items():
    assert math.isclose(frame['seconds'], expected[key]['seconds'], abs_tol=1e-6), key
    assert frame['arrowVisible'] == expected[key]['arrow'], key
    with Image.open(directory/frame['image']) as image, Image.open(directory/frame['mask']) as mask:
        assert image.mode == mask.mode == 'RGBA' and image.size == mask.size == (size, size), key
        alpha = image.getchannel('A')
        bounds = alpha.getbbox()
        assert bounds and 0 < bounds[0] < bounds[2] < size and 0 < bounds[1] < bounds[3] < size, (key, bounds)
        assert alpha.tobytes() == mask.getchannel('A').tobytes(), key
        checks.append({'key': key, 'bounds': bounds})

try:
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 14)
    title_font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 21)
except OSError:
    font = title_font = ImageFont.load_default()
cell, cell_h, top = 152, 195, 80
sheet = Image.new('RGB', (cell*8, cell_h*5+top), (36,39,43))
draw = ImageDraw.Draw(sheet)
draw.text((14,10), 'Ranger native expansion: PROVISIONAL camera and lighting', font=title_font, fill='white')
draw.text((14,42), 'Gaits / front idle / bow draw / directional aim / release. Donor clips deliberately resampled.', font=font, fill=(220,223,227))
rows = [
    ('run_native', [2]*8, list(range(0,16,2)), 128),
    ('idle_native', [0]*8, list(range(0,16,2)), 688),
    ('draw_native', [2]*8, list(range(8)), 256),
    ('aim_native', list(range(8)), [0]*8, 320),
    ('release_native', [2]*8, list(range(8)), 384),
]
for row, (track, directions, samples, first) in enumerate(rows):
    for col, (direction, sample) in enumerate(zip(directions,samples)):
        frame = lookup[f'{track}_d{direction:02d}_f{sample:02d}']
        x, y = col*cell, top+row*cell_h
        with Image.open(directory/frame['image']) as image:
            thumb = image.resize((144,144), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (x+4,y), thumb)
        index = first+sample if track == 'idle_native' else first+sample*8+(3-direction)%8
        draw.text((x+5,y+143), f'{track.removesuffix("_native")} D{direction} P{sample+1}', font=font, fill='white')
        draw.text((x+5,y+161), f'native {index} / {frame["seconds"]:.2f}s', font=font, fill=(200,204,210))
        if track == 'release_native':
            draw.text((x+5,y+179), 'arrow held' if frame['arrowVisible'] else 'arrow released', font=font, fill=(215,192,135))
sheet.save(ROOT/'output/ranger-native-expansion-contact-sheet.png')

report = {'rendered_frames':len(lookup), 'png_files':len(lookup)*2, 'size':[size,size],
          'alpha_and_mask_geometry_match':True, 'no_clipped_or_empty_frames':True,
          'plan_times_and_arrow_visibility_match':True, 'bounds':checks}
if args.atlas:
    packed_dir = ROOT/'output/ranger-atlas-native-expanded'
    atlas_manifest = json.loads((packed_dir/'atlas.json').read_text())
    merged_dir = ROOT/'output/ranger-expanded-frames'
    merged = {frame['key']:frame for frame in json.loads((merged_dir/'frames.json').read_text())['frames']}
    mapping = json.loads((ROOT/'output/ranger-native-expanded-mapping.json').read_text())['frames']
    expected_indices = set(range(328)) | set(range(384,448)) | set(range(688,704))
    assert len(atlas_manifest['frames']) == len(mapping) == 408
    assert {frame['name'] for frame in atlas_manifest['frames']} == {f'body_archer-{i}' for i in expected_indices}
    with Image.open(packed_dir/'atlas.png') as atlas, Image.open(packed_dir/'atlas_m.png') as masks:
        assert atlas.size == masks.size
        assert atlas.getchannel('A').tobytes() == masks.getchannel('A').tobytes()
        for frame in atlas_manifest['frames']:
            assert frame['pixelsPerUnit'] == atlas_manifest['pixelsPerUnit'] == 82
            assert mapping[frame['name']] == frame['sourceKey']
            source = merged[frame['sourceKey']]
            rect = frame['rect']
            x,y,w,h = (rect[name] for name in ['x','y','w','h'])
            assert 0 <= x < x+w <= atlas.width and 0 <= y < y+h <= atlas.height
            packed_bounds = (x,atlas.height-y-h,x+w,atlas.height-y)
            with Image.open(merged_dir/source['image']) as original:
                bounds = original.getchannel('A').getbbox()
                assert atlas.crop(packed_bounds).tobytes() == original.crop(bounds).tobytes(), frame['name']
                left,top,right,bottom = bounds
                expected_pivot = ((source['ground_pivot'][0]*original.width-left)/w,
                                  (source['ground_pivot'][1]*original.height-(original.height-bottom))/h)
                assert all(math.isclose(frame['pivot'][axis], value, abs_tol=1e-8) for axis,value in zip(['x','y'],expected_pivot))
        report['atlas'] = {'entries':408, 'size':list(atlas.size), 'pixelsPerUnit':82,
                           'exact_source_pixel_and_pivot_match':True, 'only_verified_primary_ranges':True}
(directory/'validation.json').write_text(json.dumps(report, indent=2))
print(json.dumps({k:v for k,v in report.items() if k != 'bounds'}, indent=2))
