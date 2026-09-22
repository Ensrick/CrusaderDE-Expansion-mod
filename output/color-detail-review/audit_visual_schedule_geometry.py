"""Read-only donor/camera continuity audit; writes reports only beside this script."""
from pathlib import Path
import json, math
import numpy as np
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
plan = json.loads((OUT / 'ranger-smooth-visual-plan.json').read_text())
donor = json.loads((ROOT / 'output/ranger-animations.json').read_text())
raw = ROOT / 'output/ranger-final-raw'
manifest = json.loads((raw / 'frames.json').read_text())
records = {f['key']: f for f in manifest['frames']}
report = {'renderedTotal': len(records), 'expectedTotal': 1232, 'completeRender': len(records) == 1232, 'tracks': {}, 'violations': []}

for track in plan['tracks']:
    key = track['key']
    if key not in ('melee_smooth_primary', 'melee_smooth_alternate', 'walk_smooth'):
        continue
    clip = donor['clips']['soldier.ranger.' + track['sourceClip']]
    times = [s['seconds'] for s in track['samples']]
    assert all(b > a for a, b in zip(times, times[1:]))
    assert min(times) >= 0 and max(times) <= clip['duration'] + 1e-7
    positions = np.asarray([p['values'] for p in clip['positions']], dtype=float)
    q0 = np.asarray(clip['rotations'][0]['values'], dtype=float)
    q1 = np.asarray(clip['rotations'][-1]['values'], dtype=float)
    q0 /= np.linalg.norm(q0, axis=1)[:, None]
    q1 /= np.linalg.norm(q1, axis=1)[:, None]
    angles = np.degrees(2 * np.arccos(np.clip(np.abs((q0 * q1).sum(axis=1)), 0, 1)))
    found = [r for r in records.values() if r['key'].startswith(key + '_')]
    geometry = []
    clipped = []
    for frame in found:
        image = Image.open(raw / frame['image']).convert('RGBA')
        width, height = image.size
        bbox = image.getchannel('A').getbbox()
        if bbox and (bbox[0] == 0 or bbox[1] == 0 or bbox[2] == width or bbox[3] == height):
            clipped.append(frame['key'])
        geometry.append({'key': frame['key'], 'size': [width, height], 'ppu': frame['pixels_per_unit'],
                         'pixelsPerWorld': width / frame['orthographicScale'],
                         'groundPixelOffset': [(frame['ground_pivot'][0] - .5) * width,
                                               (.5 - frame['ground_pivot'][1]) * height]})
    metrics = {
        'sourceClip': clip['name'], 'duration': clip['duration'], 'sampleSeconds': times,
        'samplesExpected': len(times) * 8, 'samplesRendered': len(found),
        'sourceRootPositionRange': np.ptp(positions[:, 0, :], axis=0).tolist(),
        'sourceRootEndpointDelta': (positions[-1, 0] - positions[0, 0]).tolist(),
        'maxBonePositionEndpointDelta': float(np.linalg.norm(positions[-1] - positions[0], axis=1).max()),
        'maxBoneRotationEndpointAngleDeg': float(angles.max()),
        'maxRotationEndpointBone': donor['bones'][int(angles.argmax())][0],
        'canvasGeometries': sorted(set(tuple(g['size']) for g in geometry)),
        'ppuValues': sorted(set(g['ppu'] for g in geometry)),
        'pixelsPerWorldRange': ([min(g['pixelsPerWorld'] for g in geometry), max(g['pixelsPerWorld'] for g in geometry)] if geometry else []),
        'groundPixelOffsetYRange': ([min(g['groundPixelOffset'][1] for g in geometry), max(g['groundPixelOffset'][1] for g in geometry)] if geometry else []),
        'canvasEdgeContacts': clipped,
    }
    report['tracks'][key] = metrics
    if clipped: report['violations'].append(key + ': body alpha touches canvas edge')
    if geometry and (metrics['ppuValues'] != [82] or any(abs(g['pixelsPerWorld'] - 192 / 366) > 1e-8 for g in geometry)):
        report['violations'].append(key + ': approved world scale differs')
    # Full fixed-canvas sequence; never independently recenter the model per pose.
    front = [records.get(f'{key}_d00_f{i:02}') for i in range(len(times))]
    if all(front):
        tile, label = 192, 26
        cols = 6 if len(times) == 24 else 4
        rows = math.ceil(len(times) / cols)
        sheet = Image.new('RGB', (cols * tile, rows * (tile + label)), '#252c32')
        draw = ImageDraw.Draw(sheet)
        for i, frame in enumerate(front):
            x, y = (i % cols) * tile, (i // cols) * (tile + label)
            image = Image.open(raw / frame['image']).convert('RGBA').resize((tile, tile), Image.Resampling.NEAREST)
            sheet.paste(image, (x, y), image)
            ground_y = y + round((1 - frame['ground_pivot'][1]) * tile)
            draw.line((x + tile // 2 - 4, ground_y, x + tile // 2 + 4, ground_y), fill='#b7c5d0')
            draw.text((x + 7, y + tile + 4), f'{i:02}   {frame["seconds"]:.4f} s', fill='white')
        sheet.save(OUT / f'{key}-fixed-anchor.png')

report['notes'] = [
    ('Completed1232-frame render snapshot; all new track counts are explicitly checked.' if report['completeRender'] else
     'Snapshot of an in-progress render; incomplete tracks are explicitly counted.'),
    'Root endpoint coincidence does not imply all bone poses loop exactly; report gives full-pose endpoint deltas.',
    'Preserve source root lunge with a fixed world pivot; per-frame recentering would erase authored movement.',
    'Native default simulation is40Hz. Primary48updates, alternate24updates, standard death81updates.',
    'Alternate24sample display has one native update per sample; render30Hz undersamples40Hz simulation.60Hz capture is appropriate at default speed.',
    'Walk16samples spans8 actual native movement intervals, whose durations vary with speed, terrain, and Ranger fractional slowdown.',
]
(OUT / 'visual-schedule-geometry.json').write_text(json.dumps(report, indent=2))
print(json.dumps({k: {'rendered': v['samplesRendered'], 'expected': v['samplesExpected'],
                     'rootRange': v['sourceRootPositionRange'], 'rootEndpointDelta': v['sourceRootEndpointDelta'],
                     'maxPositionEndpointDelta': v['maxBonePositionEndpointDelta'], 'maxAngleEndpointDeg': v['maxBoneRotationEndpointAngleDeg'],
                     'ppu': v['ppuValues'], 'groundOffsetY': v['groundPixelOffsetYRange'], 'edgeContacts': len(v['canvasEdgeContacts'])}
                  for k, v in report['tracks'].items()}, indent=2))
print('violations:', report['violations'])
