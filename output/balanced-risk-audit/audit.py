"""Read-only independent review of flagged blade silhouettes and peak whites."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
FOLDERS = {name: ROOT/'output'/name for name in ('ranger-final-raw', 'ranger-final-frames', 'ranger-balanced-raw', 'ranger-balanced-frames', 'ranger-refined-raw-merged')}
MANIFEST = {name: json.loads((folder/'frames.json').read_text()) for name, folder in FOLDERS.items()}
FRAMES = {name: {f['key']: f for f in data['frames']} for name, data in MANIFEST.items()}
audit = json.loads((FOLDERS['ranger-balanced-frames']/'colour-validation.json').read_text())
measure = {r['key']: r for r in audit['measurements']}
flags = audit['silhouetteReviewFlags']
assert len(flags) == 7

def load(folder, key):
    return np.array(Image.open(FOLDERS[folder]/FRAMES[folder][key]['image']).convert('RGBA'))

def shadows(folder, key):
    return json.loads((FOLDERS[folder]/FRAMES[folder][key]['shadowGeometry']).read_text())

def bbox(region):
    y, x = np.where(region)
    return [int(x.min()), int(y.min()), int(x.max()+1), int(y.max()+1)] if len(x) else None

def components(region):
    left = set(zip(*np.where(region)))
    result = []
    while left:
        first = left.pop(); stack = [first]; group = [first]
        while stack:
            y, x = stack.pop()
            for yy in range(y-1, y+2):
                for xx in range(x-1, x+2):
                    if (yy, xx) in left:
                        left.remove((yy, xx)); stack.append((yy, xx)); group.append((yy, xx))
        ys, xs = zip(*group)
        result.append(dict(pixels=len(group), bounds=[int(min(xs)), int(min(ys)), int(max(xs)+1), int(max(ys)+1)]))
    return sorted(result, key=lambda r: -r['pixels'])

font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 13)
title = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 20)
sheet = Image.new('RGB', (1200, 1470), (80, 86, 72))
draw = ImageDraw.Draw(sheet)
draw.text((14, 10), 'Independent balanced export audit: blade alpha changes and peak highlight', font=title, fill='white')
draw.text((14, 39), 'Left: previously installed art. Right: final art; cyan marks changed blade coverage. Same 1.5x source scale per pair.', font=font, fill='white')
rows = []
for index, key in enumerate(flags):
    before = load('ranger-final-raw', key)
    after = load('ranger-balanced-raw', key)
    assert before.shape == after.shape
    delta = after[:, :, 3].astype(int)-before[:, :, 3].astype(int)
    changed = delta != 0
    assert np.all(delta >= 0), key
    bt, at = shadows('ranger-final-raw', key), shadows('ranger-balanced-raw', key)
    old = shadows('ranger-refined-raw-merged', key)
    assert len(bt) == len(at) == len(old) == 2096
    assert bt[:-12] == at[:-12] == old[:-12], key
    differing = [i for i, (b, a) in enumerate(zip(bt, at)) if b != a]
    assert differing == list(range(2084, 2096)), key
    before_rec, after_rec = FRAMES['ranger-final-raw'][key], FRAMES['ranger-balanced-raw'][key]
    for field in ('clip', 'seconds', 'direction', 'renderSize', 'orthographicScale', 'ground_pivot', 'pixels_per_unit'):
        assert before_rec.get(field) == after_rec.get(field), (key, field)
    rectangle = bbox(changed)
    before_vis = Image.fromarray(load('ranger-final-frames', key))
    after_pixels = load('ranger-balanced-frames', key)
    after_pixels[changed, :3] = (0, 255, 255)
    after_pixels[changed, 3] = 255
    after_vis = Image.fromarray(after_pixels)
    bounds = bbox((np.asarray(before_vis)[:, :, 3] > 0) | (np.asarray(after_vis)[:, :, 3] > 0))
    x0, y0 = (index % 2)*600, 75+(index // 2)*345
    draw.text((x0+10, y0), key, font=font, fill='white')
    for col, im in enumerate((before_vis, after_vis)):
        im = im.crop(bounds)
        im = im.resize((round(im.width*1.5), round(im.height*1.5)), Image.Resampling.NEAREST)
        assert im.width < 294 and im.height < 275, (key, im.size)
        sheet.paste(im, (x0+col*300+(300-im.width)//2, y0+35), im)
    draw.text((x0+10, y0+315), f'{int(changed.sum())} changed blade pixels; no body alpha loss; other 2084 triangles exact', font=font, fill='white')
    rows.append(dict(key=key, changedAlphaPixels=int(changed.sum()), changedAlphaBounds=rectangle,
                     gainedAlphaMassPixels=round(float(delta.sum()/255), 5), alphaLossPixels=0,
                     bodyAndOtherPropShadowTrianglesExact=2084, onlyBladeShadowTrianglesChanged=differing,
                     poseCameraCanvasPivotExact=True, originalFlag=measure[key]['priorCoverage'],
                     explanation='The prior validator compares against obsolete antialiasing and flags centroid motion. Current-to-final alpha changes are confined to the visible widened blade. The entire body/bow/grip/guard ground projection is identical.'))

worst = max(audit['measurements'], key=lambda r: r['clippedWhiteFraction'])
key = worst['key']
raw = load('ranger-balanced-raw', key)
finished = load('ranger-balanced-frames', key)
opaque = raw[:, :, 3] >= 250
white = np.all(finished[:, :, :3] == 255, axis=2) & opaque
near = np.all(finished[:, :, :3] >= 254, axis=2) & opaque
assert int(white.sum()) == worst['clippedWhitePixels'] == 45
assert int(near.sum()) == worst['nearWhitePixels'] == 51
previous = load('ranger-final-frames', key)
previous_raw = load('ranger-final-raw', key)
previous_white = np.all(previous[:, :, :3] == 255, axis=2) & (previous_raw[:, :, 3] >= 250)
marked = finished.copy(); marked[white, :3] = (255, 0, 220)
bounds = bbox(finished[:, :, 3] > 0)
x0, y0 = 600, 75+3*345
draw.text((x0+10, y0), key+' / worst fully white fraction', font=font, fill='white')
for col, pixels in enumerate((finished, marked)):
    im = Image.fromarray(pixels).crop(bounds)
    im = im.resize((round(im.width*1.5), round(im.height*1.5)), Image.Resampling.NEAREST)
    sheet.paste(im, (x0+col*300+(300-im.width)//2, y0+35), im)
draw.text((x0+10, y0+298), 'Final / magenta marks 45 fully white pixels (1.67%); near-white 1.89%', font=font, fill='white')
draw.text((x0+10, y0+318), 'Clipping remains localized; not a zero-clipping result.', font=font, fill='white')
sheet.save(OUT/'blade-and-highlight-review.png')
crop = Image.fromarray(finished).crop(bounds)
marked_crop = Image.fromarray(marked).crop(bounds)
highlight_sheet = Image.new('RGB', (crop.width*8+30, crop.height*4+65), (80, 86, 72))
hd = ImageDraw.Draw(highlight_sheet)
hd.text((10, 10), 'Worst highlight: actual / fully white pixels marked', font=title, fill='white')
for col, im in enumerate((crop, marked_crop)):
    im = im.resize((im.width*4, im.height*4), Image.Resampling.NEAREST)
    highlight_sheet.paste(im, (10+col*(crop.width*4+10), 50), im)
highlight_sheet.save(OUT/'peak-highlight-review.png')
result = dict(passStatus=True, installedAssetsChanged=False, silhouetteFlagCount=7, flags=rows,
              peakHighlight=dict(key=key, opaqueBodyPixels=int(opaque.sum()), whitePixels=int(white.sum()),
                                 whiteFraction=worst['clippedWhiteFraction'], nearWhitePixels=int(near.sum()),
                                 nearWhiteFraction=worst['nearWhiteFraction'], originalWhitePixels=int(previous_white.sum()),
                                 whiteBounds=bbox(white), connectedRegions=components(white)),
              findings=['All seven flags are explained by the intentional widened blade; non-blade projections and frame registration are exact.',
                        'The final art still contains localized clipped highlights. The marked peak image permits visual review without claiming zero clipping.'])
(OUT/'audit.json').write_text(json.dumps(result, indent=2))
print(json.dumps(dict(passStatus=True, flags=len(rows), peakHighlight=result['peakHighlight']), indent=2))
