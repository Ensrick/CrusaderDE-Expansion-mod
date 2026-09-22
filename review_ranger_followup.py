"""Compact finished-bake review; no scene, renderer, runtime or install changes.

Run only after the full balanced finish is complete. Images are shown at a fixed
128 pixels per world unit, using each sprite's recorded ground pivot.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
REFERENCE_KEYS = (
    'walk_01_d00_f00', 'walk_01_d02_f00', 'walk_01_d03_f00', 'walk_01_d06_f00',
    'melee_smooth_primary_d00_f08', 'melee_smooth_primary_d03_f00',
    'melee_smooth_primary_d05_f08', 'melee_smooth_alternate_d00_f16',
)
PALETTE = {'Neutral': None, 'Red': (.8, .109, .219),
           'Blue': (.058, .572, .831), 'Yellow': (1, .823, .137)}
BG = (104, 110, 89)
WORLD_PPU = 128


def read_manifest(folder):
    path = folder / 'frames.json'
    data = json.loads(path.read_text())
    frames = {record['key']: record for record in data['frames']}
    assert len(frames) == len(data['frames']), f'Duplicate keys: {path}'
    return data, frames, hashlib.sha256(path.read_bytes()).hexdigest()


def tint(image, mask, color):
    pixels = np.asarray(image).copy()
    if color is not None:
        weight = np.asarray(mask)[:, :, 0, None].astype(float) / 255
        pixels[:, :, :3] = np.rint(pixels[:, :, :3] *
            ((1 - weight) + weight * np.array(color))).clip(0, 255).astype('uint8')
    assert np.array_equal(pixels[:, :, 3], np.asarray(image)[:, :, 3])
    return Image.fromarray(pixels)


def native_frame(folder, metadata, direction):
    key = f'body_swordsman-{(3-direction) % 8}'
    record = metadata[key]
    return dict(key=key, image=Image.open(folder / f'{key}.png').convert('RGBA'),
                mask=Image.open(folder / f'{key}_m.png').convert('RGBA'),
                pivot=[record['pivot']['x'], record['pivot']['y']], ppu=64)


def ranger_frame(folder, records, key):
    record = records[key]
    return dict(key=key, image=Image.open(folder / record['image']).convert('RGBA'),
                mask=Image.open(folder / record['mask']).convert('RGBA'),
                pivot=record['ground_pivot'], ppu=record['pixels_per_unit'])


def place(sheet, sprite, ground, color=None):
    image = tint(sprite['image'], sprite['mask'], color)
    ppu, pivot = sprite['ppu'], sprite['pivot']
    size = (round(image.width * WORLD_PPU / ppu), round(image.height * WORLD_PPU / ppu))
    image = image.resize(size, Image.Resampling.NEAREST)
    at = (round(ground[0] - pivot[0]*image.width),
          round(ground[1] - (1-pivot[1])*image.height))
    bounds = image.getchannel('A').getbbox()
    visible = [bounds[0]+at[0], bounds[1]+at[1], bounds[2]+at[0], bounds[3]+at[1]]
    assert 0 <= visible[0] < visible[2] <= sheet.width, (sprite['key'], visible, sheet.size)
    assert 0 <= visible[1] < visible[3] <= sheet.height, (sprite['key'], visible, sheet.size)
    sheet.paste(image, at, image)  # Straight RGBA composited over the background once.
    return dict(key=sprite['key'], ppu=ppu, worldPixelsPerUnit=WORLD_PPU,
                pivot=pivot, ground=list(ground), visibleBounds=visible)


def cloth_metrics(sprite, rectangles):
    pixels = np.asarray(sprite['image'])
    mask = np.asarray(sprite['mask'])
    selected = np.zeros(pixels.shape[:2], bool)
    for x1, y1, x2, y2 in rectangles:
        selected[y1:y2, x1:x2] = True
    selected &= (pixels[:, :, 3] >= 250) & (mask[:, :, 0] <= 32)
    rgb = pixels[:, :, :3][selected].astype(float)
    assert len(rgb), 'Empty strict cloth sample'
    luminance = rgb @ np.array([.2126, .7152, .0722])
    low, high = np.percentile(luminance, [25, 75])
    return dict(pixels=len(rgb), medianRGB=np.median(rgb, axis=0).tolist(),
                shadedQuartileMeanRGB=rgb[luminance <= low].mean(0).round(3).tolist(),
                brightQuartileMeanRGB=rgb[luminance >= high].mean(0).round(3).tolist(),
                allRGBAtLeast254=int(np.all(rgb >= 254, axis=1).sum()))


def validate_recovery_timing(final, final_frames, old_frames, contract_path, plan_path):
    contract = json.loads(contract_path.read_text())
    plan = json.loads(plan_path.read_text())
    track = next(t for t in contract['tracks'] if t['key'] == 'melee_smooth_alternate')
    planned = next(t for t in plan['tracks'] if t['key'] == 'melee_smooth_alternate')
    assert track['samples'] == 24 and track['hitSample'] == 8 and track['hitSeconds'] == .5
    times = {sample.get('sampleIndex', index): sample['seconds']
             for index, sample in enumerate(planned['samples'])}
    assert set(times) == set(range(24)) and times[8] == .5
    expected = dict(alternateMeleeHitSample=8, alternateMeleeSamples=24,
                    alternateMeleeHitSeconds=.5, alternateCycleUpdates=48,
                    alternateRecoveryUpdates=32)
    assert all(final.get('animationTiming', {}).get(key) == value
               for key, value in expected.items()), 'Unexpected alternate timing metadata'
    changed, alternate, unchanged_other = [], 0, 0
    for key, after in final_frames.items():
        before = old_frames[key]
        if after['clip'] == 'melee_smooth_alternate':
            assert before['clip'] == after['clip']
            assert after['sourceClip'] == before['sourceClip'] == planned['sourceClip'], key
            assert after['sample'] == before['sample'] and after['direction'] == before['direction'], key
            assert after['seconds'] == times[after['sample']], ('Exact recovery-plan time', key)
            alternate += 1
            if after['seconds'] != before['seconds']:
                changed.append(dict(key=key, beforeSeconds=before['seconds'], afterSeconds=after['seconds']))
        else:
            assert after['seconds'] == before['seconds'], ('Undeclared timing change', key)
            unchanged_other += 1
    assert alternate == 24*8, 'Incomplete alternate track'
    return dict(metadata=expected, alternateFramesMatchingExactPlan=alternate,
                unchangedOtherFrameTimes=unchanged_other, changedAlternateTimes=changed,
                contract=str(contract_path.resolve()), plan=str(plan_path.resolve()),
                contractSHA256=hashlib.sha256(contract_path.read_bytes()).hexdigest(),
                planSHA256=hashlib.sha256(plan_path.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'output/ranger-balanced-frames')
    parser.add_argument('--overnight', type=Path, default=ROOT/'output/ranger-final-frames')
    parser.add_argument('--output', type=Path, default=ROOT/'output/ranger-balanced-review')
    parser.add_argument('--expected-frames', type=int, default=1232)
    parser.add_argument('--timing-contract', type=Path,
                        default=ROOT/'output/stab-recovery-review/recovery-visual-contract.json')
    parser.add_argument('--timing-plan', type=Path,
                        default=ROOT/'output/stab-recovery-review/recovery-visual-plan.json')
    args = parser.parse_args()
    old, old_frames, old_hash = read_manifest(args.overnight)
    final, final_frames, final_hash = read_manifest(args.input)
    assert len(final_frames) == args.expected_frames, 'Final bake is incomplete'
    assert final_frames.keys() == old_frames.keys(), 'Semantic frame inventory changed'
    timing_checks = validate_recovery_timing(final, final_frames, old_frames,
                                             args.timing_contract, args.timing_plan)
    assert final['settings']['lighting'] == 'balanced-v6'
    assert final['settings']['sword']['profile'] == 'readable-v3'
    assert final['settings']['materialBinding'] == 'preserved-per-polygon'
    assert final['finishSettings'] == old['finishSettings'], 'Body finishing changed'
    for key in ('cameraElevation', 'pixelsPerWorld', 'pixelsPerUnit', 'samples', 'denoise',
                'pixelFilter', 'colourTextureHash', 'outlineRadius'):
        assert final['settings'][key] == old['settings'][key], key
    assert final['settings']['cameraElevation'] == 30
    assert final['settings']['pixelsPerUnit'] == 82
    assert final['settings']['pixelsPerWorld'] == 192/366
    report = dict(version=1, input=str(args.input.resolve()), overnight=str(args.overnight.resolve()),
                  finalManifestSHA256=final_hash, overnightManifestSHA256=old_hash,
                  finalFrameCount=len(final_frames), referencePoseCount=len(REFERENCE_KEYS),
                  worldPixelsPerUnit=WORLD_PPU, displayNativeMagnification=2,
                  finalLighting=final['settings']['lighting'],
                  finalSwordProfile=final['settings']['sword']['profile'],
                  animationTimingChecks=timing_checks,
                  palette=PALETTE, referenceChecks=[], placements=[],
                  note='Asset preview, not gameplay capture. Native64 and Ranger82 are shown at128world pixels with original ground pivots. Only eight reference masks are audited here; the main asset validator owns full geometry and atlas validation.')
    for key in REFERENCE_KEYS:
        before, after = old_frames[key], final_frames[key]
        for field in ('clip', 'sourceClip', 'direction', 'sample', 'arrowVisible',
                      'swordVisible', 'renderSize', 'orthographicScale', 'pixels_per_unit'):
            assert before.get(field) == after.get(field), (key, field)
        assert np.allclose(before['ground_pivot'], after['ground_pivot'], atol=1e-7, rtol=0), key
        source = ranger_frame(args.input, final_frames, key)
        image, mask = np.asarray(source['image']), np.asarray(source['mask'])
        assert image.shape == mask.shape
        assert np.array_equal(image[:, :, 3], mask[:, :, 3]), ('Mask alpha', key)
        assert source['image'].size == (after['renderSize'], after['renderSize'])
        opaque = image[:, :, 3] >= 250
        report['referenceChecks'].append(dict(key=key, poseMetadataMatchesExceptDeclaredAlternateTime=True,
            secondsMatchOvernight=before['seconds'] == after['seconds'],
            timeMatchesRecoveryPlan=True if after['clip'] == 'melee_smooth_alternate' else None,
            groundPivotMatches=True, maskAlphaExact=True, imageSize=source['image'].size,
            opaquePixels=int(opaque.sum()),
            allRGBAtLeast254=int(np.all(image[:, :, :3][opaque] >= 254, axis=1).sum()),
            anyChannel255=int(np.any(image[:, :, :3][opaque] == 255, axis=1).sum())))
    native_folder = ROOT/'output/color-detail-review/native-military'
    native_meta = {s['name']: s for s in json.loads((native_folder.parent/'native-military-metadata.json').read_text())['sprites']}
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
    title = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 22)
    args.output.mkdir(parents=True, exist_ok=True)

    # Two rows and three columns: a front cloth reference, then an exposed
    # melee blade. Native headings match, but authored poses differ.
    sheet = Image.new('RGB', (930, 720), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 10), 'Ranger artwork / cloth depth and sword readability', font=title, fill='white')
    draw.text((18, 42), 'Same world scale and ground pivots. Native poses differ; this is an asset preview.', font=font, fill='white')
    labels = ['Native Swordsman', 'Overnight Ranger', 'Final balanced Ranger']
    for col, label in enumerate(labels):
        draw.text((col*310+28, 78), label, font=title, fill='white')
    rows = [(0, 'walk_01_d00_f00', 'Front cloth', 345),
            (3, 'melee_smooth_primary_d03_f00', 'Sword / melee', 644)]
    for direction, key, label, ground_y in rows:
        sprites = [native_frame(native_folder, native_meta, direction),
                   ranger_frame(args.overnight, old_frames, key),
                   ranger_frame(args.input, final_frames, key)]
        for col, sprite in enumerate(sprites):
            report['placements'].append(place(sheet, sprite, (col*310+151, ground_y)))
        draw.text((20, ground_y+35), label, font=font, fill='white')
    draw.text((18, 696), '128 pixels/world unit (2x native64 display). Camera30 / RangerPPU82 retained.', font=font, fill='white')
    sheet.save(args.output/'ranger-final-followup.png')

    strip = Image.new('RGB', (1200, 390), BG)
    draw = ImageDraw.Draw(strip)
    draw.text((18, 12), 'Final Ranger / native team colours', font=title, fill='white')
    draw.text((18, 45), 'Native Swordsman beside final Ranger; same128world pixels and unmodified team-mask formula.', font=font, fill='white')
    native_front = native_frame(native_folder, native_meta, 0)
    final_front = ranger_frame(args.input, final_frames, 'walk_01_d00_f00')
    for col, (label, color) in enumerate(PALETTE.items()):
        draw.text((col*300+18, 80), label, font=title, fill='white')
        for slot, sprite in enumerate((native_front, final_front)):
            report['placements'].append(place(strip, sprite,
                (col*300 + (78 if slot == 0 else 221), 307), color))
            draw.text((col*300+(32 if slot == 0 else 187), 358),
                      'Swordsman' if slot == 0 else 'Ranger', font=font, fill='white')
    strip.save(args.output/'ranger-final-native-palette.png')
    native_rects = [(13, 50, 19, 67), (25, 51, 30, 64)]
    ranger_rects = [(117, 139, 124, 152), (130, 139, 138, 151)]
    report['strictFrontCloth'] = {
        'native': cloth_metrics(native_front, native_rects),
        'overnight': cloth_metrics(ranger_frame(args.overnight, old_frames, 'walk_01_d00_f00'), ranger_rects),
        'final': cloth_metrics(final_front, ranger_rects),
    }
    (args.output/'review-validation.json').write_text(json.dumps(report, indent=2))
    (args.output/'README.md').write_text(
        '# Final Ranger artwork comparison\n\n'
        '`ranger-final-followup.png` is a compact native/overnight/final comparison of front cloth and melee sword. '
        'Native and donor headings match; their authored poses differ. '
        '`ranger-final-native-palette.png` shows neutral/red/blue/yellow using the native mask-R tint formula.\n\n'
        'Every sprite uses128pixels per world unit with its original ground pivot; native assets use64PPU and Ranger assets82PPU. '
        'There is no per-sprite bounding-box normalization. These are finished asset previews, not gameplay captures.\n\n'
        'Eight standing/melee reference poses passed source/action/direction/canvas/pivot metadata comparisons with the overnight bake and exact new colour/mask-alpha checks. '
        'The only allowed time change is the alternate-melee resampling: all192 alternate frame times must exactly match the recovery visual plan, '
        'with24 samples, hitSample8 at donor second.5, a48-update cycle and32-update recovery recorded in the final manifest. '
        'Every non-alternate frame time remains exact. '
        'The final1232-frame manifest inventory matches the overnight inventory. The main validator owns the full atlas and geometry audit. '
        'Blade geometry and balanced lighting deliberately differ; the helper does not assert whole-body pixel identity.\n\n'
        'The strict cloth metrics reuse the prior semantic rectangles, opaque alpha>=250 and teamR<=32; shade/bright are lower/upper luminance quartiles. '
        'Highlight counts are reported honestly in `review-validation.json`.\n\n'
        'Reproduce with bundled Python `review_ranger_followup.py` after the full balanced finish is complete. '
        'This helper changes only its output review folder; it does not install assets or launch applications.\n')
    print(json.dumps(dict(referencePoseCount=8, referenceChecksPass=True,
                         strictFrontCloth=report['strictFrontCloth'], output=str(args.output.resolve())), indent=2))


if __name__ == '__main__':
    main()
