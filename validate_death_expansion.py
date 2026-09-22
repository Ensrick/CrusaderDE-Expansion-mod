"""Validate death render geometry, original coverage preservation, atlas pixels and pivots."""
from pathlib import Path
import json
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
directory = ROOT/'output/ranger-death-renders'
manifest = json.loads((directory/'frames.json').read_text())
plan = json.loads((ROOT/'output/ranger-death-expansion-plan.json').read_text())
lookup = {frame['key']:frame for frame in manifest['frames']}
assert len(lookup) == len(manifest['frames']) == 192
padding_directory = ROOT/'output/ranger-death-padding-renders'
padding_manifest = json.loads((padding_directory/'frames.json').read_text())
for frame in padding_manifest['frames']:
    item = dict(frame)
    item['image'] = '../ranger-death-padding-renders/'+item['image']
    item['mask'] = '../ranger-death-padding-renders/'+item['mask']
    assert item['key'] in lookup
    lookup[item['key']] = item
assert lookup.keys() == {f'death_native_d{d:02d}_f{p:02d}' for d in range(8) for p in range(24)}
size = manifest['camera']['resolution']
# The larger canvas must preserve the established pixels/world-unit scale.
assert math.isclose(size / manifest['camera']['orthographic_scale'], 192/366, abs_tol=1e-12)
bounds_report = []
for key, frame in lookup.items():
    assert frame['sourceClip'] == 'soldier.generic.death_arrow_1'
    assert math.isclose(frame['seconds'], plan['tracks'][0]['samples'][frame['sample']]['seconds'], abs_tol=1e-8)
    assert not frame['arrowVisible']
    with Image.open(directory/frame['image']) as image, Image.open(directory/frame['mask']) as mask:
        frame_size = frame.get('renderSize',size)
        assert math.isclose(frame_size/frame.get('orthographicScale',488),192/366,abs_tol=1e-12)
        assert image.mode == mask.mode == 'RGBA' and image.size == mask.size == (frame_size,frame_size)
        alpha = image.getchannel('A')
        bounds = alpha.getbbox()
        assert bounds and 0 < bounds[0] < bounds[2] < frame_size and 0 < bounds[1] < bounds[3] < frame_size, (key,bounds)
        assert alpha.tobytes() == mask.getchannel('A').tobytes(), key
        bounds_report.append({'key':key,'bounds':bounds})

mapping = json.loads((ROOT/'output/ranger-native-death-mapping.json').read_text())['frames']
old_mapping = json.loads((ROOT/'output/ranger-native-expanded-mapping.json').read_text())['frames']
assert all(mapping[name] == key for name,key in old_mapping.items())
expected_names = set(old_mapping) | {f'body_archer-{i}' for i in range(1176,1368)}
assert set(mapping) == expected_names and len(mapping) == 600
for index in range(1176,1368):
    assert mapping[f'body_archer-{index}'] == f'death_native_d{(3-index%8)%8:02d}_f{(index-1176)//8:02d}'
packed_dir = ROOT/'output/ranger-atlas-death-expanded'
atlas_manifest = json.loads((packed_dir/'atlas.json').read_text())
merged_dir = ROOT/'output/ranger-death-expanded-frames'
merged = {f['key']:f for f in json.loads((merged_dir/'frames.json').read_text())['frames']}
assert len(atlas_manifest['frames']) == 600 and {f['name'] for f in atlas_manifest['frames']} == expected_names
with Image.open(packed_dir/'atlas.png') as atlas, Image.open(packed_dir/'atlas_m.png') as masks:
    assert atlas.size == masks.size and atlas.getchannel('A').tobytes() == masks.getchannel('A').tobytes()
    for frame in atlas_manifest['frames']:
        assert frame['pixelsPerUnit'] == atlas_manifest['pixelsPerUnit'] == 82
        assert mapping[frame['name']] == frame['sourceKey']
        source = merged[frame['sourceKey']]
        x,y,w,h = (frame['rect'][name] for name in ['x','y','w','h'])
        assert 0 <= x < x+w <= atlas.width and 0 <= y < y+h <= atlas.height
        packed_bounds = (x,atlas.height-y-h,x+w,atlas.height-y)
        with Image.open(merged_dir/source['image']) as original, Image.open(merged_dir/source['mask']) as original_mask:
            bounds = original.getchannel('A').getbbox()
            assert atlas.crop(packed_bounds).tobytes() == original.crop(bounds).tobytes(), frame['name']
            assert masks.crop(packed_bounds).tobytes() == original_mask.crop(bounds).tobytes(), frame['name']
            left,top,right,bottom = bounds
            expected_pivot = ((source['ground_pivot'][0]*original.width-left)/w,
                              (source['ground_pivot'][1]*original.height-(original.height-bottom))/h)
            assert all(math.isclose(frame['pivot'][axis], value, abs_tol=1e-8) for axis,value in zip(['x','y'],expected_pivot))
    atlas_size = list(atlas.size)

font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',14)
title_font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',21)
cell_w,cell_h,top = 192,222,78
sheet = Image.new('RGB',(8*cell_w,4*cell_h+top),(36,39,43))
draw = ImageDraw.Draw(sheet)
draw.text((14,10),'Ranger standard death: PROVISIONAL camera / lighting / shared-clip retargeting',font=title_font,fill='white')
draw.text((14,43),'Actual donor Soldier death_arrow_1, resampled to 24 native poses; corpse preserved through native fade.',font=font,fill=(220,223,227))
rows = [([2]*8,[0,3,6,9,12,15,19,23]), (list(range(8)),[8]*8), (list(range(8)),[16]*8), (list(range(8)),[23]*8)]
for row,(directions,phases) in enumerate(rows):
    for col,(direction,phase) in enumerate(zip(directions,phases)):
        frame = lookup[f'death_native_d{direction:02d}_f{phase:02d}']
        x,y = col*cell_w,top+row*cell_h
        with Image.open(directory/frame['image']) as image:
            common_canvas = Image.new('RGBA',(384,384))
            offset = (384-image.width)//2
            common_canvas.paste(image,(offset,offset))
            thumb = common_canvas.resize((192,192),Image.Resampling.LANCZOS)
            sheet.paste(thumb,(x,y),thumb)
            anchor_x = x+(frame['ground_pivot'][0]*image.width+offset)/2
            anchor_y = y+((1-frame['ground_pivot'][1])*image.height+offset)/2
            draw.line((anchor_x-4,anchor_y,anchor_x+4,anchor_y),fill=(80,210,225),width=1)
            draw.line((anchor_x,anchor_y-4,anchor_x,anchor_y+4),fill=(80,210,225),width=1)
        index = 1176+phase*8+(3-direction)%8
        draw.text((x+6,y+187),f'D{direction} phase {phase+1} / native {index}',font=font,fill='white')
        draw.text((x+6,y+204),f'donor {frame["seconds"]:.2f}s',font=font,fill=(210,214,220))
sheet.save(ROOT/'output/ranger-death-expansion-contact-sheet.png')
shared = json.loads((ROOT/'output/ranger-shared-death-animations.json').read_text())
mesh = json.loads((ROOT/'output/ranger-model.json').read_text())
# Matching root rest rotations mean rest-relative transfer preserves the
# horizontal length of donor translation, in every rendered facing.
assert shared['bones'][0][0] == mesh['bones'][0][0] == 'Bip01'
assert shared['bones'][0][5] == mesh['bones'][0][5]
positions = shared['clips']['soldier.generic.death_arrow_1']['positions']
root_start = positions[0]['values'][0]
root_end = positions[-1]['values'][0]
max_horizontal = max(math.hypot(key['values'][0][0]-root_start[0],key['values'][0][1]-root_start[1]) for key in positions)
pixel_upper_bound = max_horizontal*192/366
report = {'new_semantic_frames':192,'retained_render_png_files':384,
          'padding_rerenders':len(padding_manifest['frames']),'canvas_sizes':[256,384],
          'render_pixel_scale_preserved':True,'no_clipped_or_empty_frames':True,
          'alpha_and_mask_geometry_match':True,'planned_times_match':True,
          'old_408_entry_mapping_preserved':True,'new_native_range':[1176,1367],
          'atlas_entries':600,'unique_semantic_frames':len(merged),'atlas_size':atlas_size,
          'pixels_per_unit':82,'exact_source_pixels_masks_and_pivots_match':True,
          'root_motion':{'source_units_max_horizontal_from_first_pose':max_horizontal,
                         'sprite_pixel_max_horizontal_upper_bound':pixel_upper_bound,
                         'ratio_to_approximate_102px_standing_human_height':pixel_upper_bound/102,
                         'root_start':root_start,'root_end':root_end,
                         'note':'Forward fall of under one standing human height; ground-anchor crosses use the original unit tile. No root-motion subtraction applied.'},
          'installed':False,'in_game_death_validated':False,'bounds':bounds_report}
(directory/'validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k != 'bounds'},indent=2))
