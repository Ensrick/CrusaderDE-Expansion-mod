"""Bounded cloth-tone review; no installed assets or runtime files are changed."""
from pathlib import Path
import argparse
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output/cloth-contrast-review'
REF = ROOT / 'output/color-detail-review'
DIRS = (0, 2, 3, 6)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--profile', choices=('cloth', 'overhead', 'balanced'), default='cloth')
args = parser.parse_args()
LABELS = ('Native Swordsman', 'Installed Ranger', 'Gentle cloth', 'Directional contrast')
FOLDERS = {
    LABELS[0]: REF / 'native-military',
    LABELS[1]: ROOT / 'output/ranger-final-frames',
    LABELS[2]: OUT / 'gentle',
    LABELS[3]: OUT / 'directional',
    'Moderate cloth': OUT / 'moderate',
}
PREFIX = 'cloth-contrast'
METRICS_NAME = 'comparison-metrics.json'
if args.profile == 'overhead':
    LABELS = ('Native Swordsman', 'Installed Ranger', 'Higher light', 'Steeper light')
    FOLDERS = {LABELS[0]: REF / 'native-military',
               LABELS[1]: ROOT / 'output/ranger-final-frames',
               LABELS[2]: OUT / 'overhead-v4', LABELS[3]: OUT / 'overhead-v5'}
    PREFIX = 'overhead-lighting'
    METRICS_NAME = 'overhead-lighting-metrics.json'
elif args.profile == 'balanced':
    LABELS = ('Native Swordsman', 'Installed Ranger', 'Balanced light', 'Higher light')
    FOLDERS = {LABELS[0]: REF / 'native-military',
               LABELS[1]: ROOT / 'output/ranger-final-frames',
               LABELS[2]: OUT / 'balanced-v6', LABELS[3]: OUT / 'overhead-v4'}
    PREFIX = 'balanced-lighting'
    METRICS_NAME = 'balanced-lighting-metrics.json'
NATIVE = {f['name']: f for f in json.loads((REF / 'native-military-metadata.json').read_text())['sprites']}
MANIFESTS = {label: json.loads((folder / 'frames.json').read_text())
             for label, folder in FOLDERS.items() if label != LABELS[0]}
FRAMES = {label: {f['key']: f for f in data['frames']} for label, data in MANIFESTS.items()}
FONT = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
TITLE = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 21)
BG = (104, 110, 89)
PALETTE = {'Neutral': None, 'Red': (.8, .109, .219), 'Blue': (.058, .572, .831)}


def frame(label, direction):
    folder = FOLDERS[label]
    native = label == LABELS[0]
    key = f'body_swordsman-{(3-direction)%8}' if native else f'walk_01_d{direction:02d}_f00'
    rec = NATIVE[key] if native else FRAMES[label][key]
    image = Image.open(folder / (key + '.png' if native else rec['image'])).convert('RGBA')
    mask = Image.open(folder / (key + '_m.png' if native else rec['mask'])).convert('RGBA')
    pivot = [rec['pivot']['x'], rec['pivot']['y']] if native else rec['ground_pivot']
    return image, mask, pivot, 64 if native else rec['pixels_per_unit'], rec


def draw_sprite(sheet, label, direction, ground, color=None):
    image, mask, pivot, ppu, _ = frame(label, direction)
    pixels = np.asarray(image).copy()
    if color is not None:
        tint = np.asarray(mask)[:, :, 0, None].astype(float) / 255
        pixels[:, :, :3] = np.rint(pixels[:, :, :3] * ((1-tint)+tint*np.array(color))).clip(0, 255).astype('uint8')
    image = Image.fromarray(pixels).resize(
        (round(image.width*128/ppu), round(image.height*128/ppu)), Image.Resampling.NEAREST)
    at = (round(ground[0]-pivot[0]*image.width), round(ground[1]-(1-pivot[1])*image.height))
    sheet.paste(image, at, image)


def cloth_metrics(pixels, region):
    rgb = pixels[:, :, :3][region].astype(float)
    assert len(rgb), 'Empty cloth region'
    y = rgb @ np.array([.2126, .7152, .0722])
    low, high = np.percentile(y, [25, 75])
    luminance = pixels[:, :, :3].astype(float) @ np.array([.2126, .7152, .0722])
    dx = np.abs(np.diff(luminance, axis=1))[region[:, :-1] & region[:, 1:]]
    dy = np.abs(np.diff(luminance, axis=0))[region[:-1] & region[1:]]
    adjacent = np.concatenate((dx, dy))
    return dict(pixels=len(rgb), meanRGB=rgb.mean(0).round(3).tolist(),
                medianRGB=np.median(rgb, axis=0).tolist(),
                lumaPercentiles={str(q): round(float(np.percentile(y, q)), 3) for q in (10, 25, 50, 75, 90)},
                shadedQuartileMeanRGB=rgb[y <= low].mean(0).round(3).tolist(),
                brightQuartileMeanRGB=rgb[y >= high].mean(0).round(3).tolist(),
                medianRedMinusBlue=float(np.median(rgb[:, 0]-rgb[:, 2])),
                allRGBAtLeast254=int((rgb.min(1) >= 254).sum()),
                adjacentLumaMean=round(float(adjacent.mean()), 3),
                adjacentLumaP90=round(float(np.percentile(adjacent, 90)), 3))


checks = []
for label in tuple(FOLDERS)[2:]:
    assert MANIFESTS[label]['finishSettings'] == MANIFESTS[LABELS[1]]['finishSettings']
    settings = MANIFESTS[label]['settings']
    baseline_settings = MANIFESTS[LABELS[1]]['settings']
    allowed_changes = {'colourTexture', 'colourTextureHash'}
    if label == 'Directional contrast':
        allowed_changes.update(('lighting', 'keySize', 'fillEnergy', 'ambient'))
        assert settings['lighting'] == 'contrast-v3'
        assert settings['keySize'] == 180 and settings['fillEnergy'] == 600000
        assert abs(settings['ambient']-.22) < 1e-7
    if args.profile in ('overhead', 'balanced'):
        # Source cloth is deliberately identical; these are lighting previews.
        allowed_changes = {'version', 'lighting', 'keyLocation', 'keyEnergy', 'keySize', 'fillEnergy', 'ambient'}
        expected = {
            'Balanced light': ('balanced-v6', [-195, -280, 615], 3250000, 160, 700000, .18),
            'Higher light': ('overhead-v4', [-220, -200, 750], 4000000, 140, 650000, .20),
            'Steeper light': ('overhead-v5', [-120, -140, 830], 4400000, 100, 600000, .14),
        }[label]
        for field, value in zip(('lighting', 'keyLocation', 'keyEnergy', 'keySize', 'fillEnergy'), expected[:-1]):
            assert settings[field] == value, (label, field)
        assert abs(settings['ambient']-expected[-1]) < 1e-7
        assert settings['version'] == 6
        assert settings['materialBinding'] == 'preserved-per-polygon'
        assert settings['sword'] == {'profile': 'original'}
        assert set(settings)-set(baseline_settings) == {'materialBinding', 'sword'}
    for field in baseline_settings:
        if field not in allowed_changes:
            assert settings[field] == baseline_settings[field], (label, field)
    for direction in DIRS:
        base, base_mask, pivot, ppu, before = frame(LABELS[1], direction)
        candidate, candidate_mask, after_pivot, after_ppu, after = frame(label, direction)
        assert candidate.size == base.size
        assert candidate.getchannel('A').tobytes() == base.getchannel('A').tobytes(), (label, direction, 'alpha')
        assert candidate_mask.tobytes() == base_mask.tobytes(), (label, direction, 'mask')
        assert pivot == after_pivot and ppu == after_ppu
        for field in ('seconds', 'direction', 'renderSize', 'orthographicScale', 'swordVisible'):
            assert before[field] == after[field], (label, direction, field)
        before_shadow = (FOLDERS[LABELS[1]] / before['shadowGeometry']).resolve()
        after_shadow = (FOLDERS[label] / after['shadowGeometry']).resolve()
        assert before_shadow.read_bytes() == after_shadow.read_bytes(), (label, direction, 'shadow')
        checks.append(dict(candidate=label, direction=direction, alphaExact=True, maskExact=True,
                           pivotExact=True, scaleExact=True, shadowGeometryExact=True,
                           allowedSettingsChanges=sorted(allowed_changes)))

cases = {}
for label in FOLDERS:
    image, mask, _, ppu, _ = frame(label, 0)
    pixels, mask_pixels = np.asarray(image), np.asarray(mask)
    rects = [(13, 50, 19, 67), (25, 51, 30, 64)] if label == LABELS[0] else [(117, 139, 124, 152), (130, 139, 138, 151)]
    region = np.zeros(pixels.shape[:2], bool)
    for x1, y1, x2, y2 in rects:
        region[y1:y2, x1:x2] = True
    region &= (pixels[:, :, 3] >= 250) & (mask_pixels[:, :, 0] <= 32)
    size = (round(image.width*64/ppu), round(image.height*64/ppu))
    world_pixels = np.asarray(image.resize(size, Image.Resampling.NEAREST))
    world_region = np.asarray(Image.fromarray(region).resize(size, Image.Resampling.NEAREST))
    cases[label] = dict(rectangles=rects, sourceCloth=cloth_metrics(pixels, region),
                        at64WorldPixelsCloth=cloth_metrics(world_pixels, world_region))

balanced_between = None
if args.profile == 'balanced':
    for metric in ('meanRGB', 'medianRGB', 'shadedQuartileMeanRGB', 'brightQuartileMeanRGB'):
        installed = np.array(cases['Installed Ranger']['sourceCloth'][metric])
        balanced = np.array(cases['Balanced light']['sourceCloth'][metric])
        higher = np.array(cases['Higher light']['sourceCloth'][metric])
        assert np.all(higher <= balanced) and np.all(balanced <= installed), metric
    balanced_between = True

strip = Image.new('RGB', (880, 370), BG)
draw = ImageDraw.Draw(strip)
heading = {'cloth': 'Ranger cloth and lighting contrast comparison',
           'overhead': 'Ranger: higher light and stronger form shadows',
           'balanced': 'Ranger: balanced lighting with deeper outfit shadows'}[args.profile]
draw.text((12, 9), heading, font=TITLE, fill='white')
draw.text((12, 42), 'Offline preview at 2x game-relative scale. Both candidates remain uninstalled.', font=FONT, fill='white')
for col, label in enumerate(LABELS):
    draw_sprite(strip, label, 0, (110+col*220, 296))
    draw.text((col*220+25, 342), label, font=FONT, fill='white')
strip.save(OUT / f'{PREFIX}-comparison.png')

teams = Image.new('RGB', (880, 960), BG)
draw = ImageDraw.Draw(teams)
profile_title = {'cloth': 'Cloth contrast', 'overhead': 'Higher light', 'balanced': 'Balanced light'}[args.profile]
draw.text((12, 9), profile_title+' / original native team palette', font=TITLE, fill='white')
draw.text((12, 41), 'Offline source sprites, fixed scale and ground pivots; not a gameplay capture.', font=FONT, fill='white')
for col, label in enumerate(LABELS):
    draw.text((col*220+25, 69), label, font=FONT, fill='white')
for row, (name, color) in enumerate(PALETTE.items()):
    draw.text((12, 99+row*280), name, font=FONT, fill='white')
    for col, label in enumerate(LABELS):
        draw_sprite(teams, label, 0, (110+col*220, 318+row*280), color)
teams.save(OUT / f'{PREFIX}-team-colors.png')

facings = Image.new('RGB', (1000, 1280), BG)
draw = ImageDraw.Draw(facings)
draw.text((12, 9), profile_title+' / four matched facings', font=TITLE, fill='white')
draw.text((12, 41), '2x game-relative scale, nearest sampling, fixed pivots. Candidates are review-only.', font=FONT, fill='white')
for col, direction in enumerate(DIRS):
    draw.text((75+col*250, 69), f'Direction {direction:02d}', font=FONT, fill='white')
for row, label in enumerate(LABELS):
    draw.text((12, 98+row*290), label, font=FONT, fill='white')
    for col, direction in enumerate(DIRS):
        draw_sprite(facings, label, direction, (125+col*250, 322+row*290))
facings.save(OUT / f'{PREFIX}-four-facings.png')

report = dict(passStatus=True, profile=args.profile, installedAssetsChanged=False,
              balancedClothBetweenInstalledAndHigher=balanced_between,
              method='Same strict front-tunic rectangles as the prior audit; opaque alpha>=250 and teamR<=32. Quartiles are within the same selected region. Detail differences are not an absolute sharpness score because authored folds differ. Native player tints are multiplied using existing maskR.',
              cases=cases, exactGeometryChecks=checks,
              outputs=[f'{PREFIX}-comparison.png', f'{PREFIX}-team-colors.png', f'{PREFIX}-four-facings.png'])
(OUT / METRICS_NAME).write_text(json.dumps(report, indent=2))
print(json.dumps(dict(passStatus=True, cases={label: record['sourceCloth'] for label, record in cases.items()}, outputs=report['outputs']), indent=2))
