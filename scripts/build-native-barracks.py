"""Retile extracted native Barracks artwork; no generated artwork or game launch.

Example: python scripts/build-native-barracks.py --snapshot output/headless-tests/maps/NAME.map.hud.json
Order, cost, availability, and measured card geometry come from the current
headless HUD snapshot. This produces an offline art preview, not a game screenshot.
"""
from pathlib import Path
import argparse, hashlib, json, re
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'output/ui-capacity-review/assets'
OUT = ROOT / 'output/ui-capacity-review/native-expanded'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--assets-dir', type=Path, default=ASSETS,
                   help='Directory containing the extracted native frame and seven portrait crops')
    p.add_argument('--out-dir', type=Path, default=OUT,
                   help='Directory for offline reviews and provenance')
    p.add_argument('--target', type=Path,
                   default=ROOT / 'ui-research/Assets/barracks-expanded-native.png',
                   help='Retiled PNG path; set to an output/candidates path for a safe review build')
    args = p.parse_args()
    assets_dir = args.assets_dir.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    source_path = assets_dir / 'barracks-background.png'
    source = Image.open(source_path).convert('RGBA')
    assert source.size == (1600, 390)
    result = source.copy()
    changed_box = (24, 58, 1112, 282)
    work = source.copy()
    # Each source arch is 156 pixels wide. Preserve the curved head's proportions
    # at 78/156 scale; extend only the straight jamb/body into the full-height row.
    # This keeps a natural curved head rather than flattening a complete arch.
    source_x = [20, 175, 329, 483, 637, 791, 946]
    slices = [('head', 57, 121, 32), ('body', 121, 276, 186), ('plinth', 276, 287, 6)]
    tiles = []
    for row in range(1):
        for col in range(14):
            sx = source_x[col % len(source_x)]
            tile = Image.new('RGBA', (78, 224))
            ty = 0
            for name, sy0, sy1, height in slices:
                piece = source.crop((sx, sy0, sx + 156, sy1))
                piece = piece.resize((78, height), Image.Resampling.LANCZOS)
                tile.paste(piece, (0, ty))
                ty += height
            dx, dy = 19 + 78 * col, 58
            work.paste(tile, (dx, dy))
            tiles.append({'row': row, 'column': col, 'sourceX': sx,
                          'destination': [dx, dy, dx + 78, dy + 224],
                          'cardLogical': [11 + 39 * col, 29, 36, 108]})
    result.paste(work.crop(changed_box), changed_box[:2])
    # Keep the original right-hand stone jamb too.
    result.paste(source.crop((1104, 0, 1600, 390)), (1104, 0))
    # The original first lower weapon recess has only half of the soft top
    # shadow. Transplant the complete shadow/interior from the adjacent native
    # recess; keep the first recess's stone frame and the horizontal rail.
    shadow_source = (162, 287, 268, 390)
    shadow_target = (33, 287, 139, 390)
    result.paste(source.crop(shadow_source), shadow_target[:2])
    # Retain the original panel silhouette/alpha, including the outer stone edge.
    result.putalpha(source.getchannel('A'))
    output = args.target.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    result.save(output)
    # RGBA bytes outside the two authorized edit rectangles remain identical.
    difference = ImageChops.difference(source, result)
    bbox = difference.convert('RGB').getbbox()
    outside = difference.copy()
    outside_draw = ImageDraw.Draw(outside)
    for x0, y0, x1, y1 in (changed_box, shadow_target):
        outside_draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(0, 0, 0, 0))
    equipment_diff = ImageChops.difference(source.crop((0, 286, 1600, 390)),
                                           result.crop((0, 286, 1600, 390)))
    ImageDraw.Draw(equipment_diff).rectangle((shadow_target[0], shadow_target[1] - 286,
                                               shadow_target[2] - 1, shadow_target[3] - 287),
                                              fill=(0, 0, 0, 0))
    checks = {
        'rightX1124PlusRGBAExact': source.crop((1124, 0, 1600, 390)).tobytes() == result.crop((1124, 0, 1600, 390)).tobytes(),
        'equipmentExceptFirstRecessRGBAExact': equipment_diff.getbbox() is None,
        'battlementsYBelow58RGBAExact': source.crop((0, 0, 1600, 58)).tobytes() == result.crop((0, 0, 1600, 58)).tobytes(),
        'outerLeftXBelow24RGBAExact': source.crop((0, 0, 24, 390)).tobytes() == result.crop((0, 0, 24, 390)).tobytes(),
        'outerRightX1104PlusRGBAExact': source.crop((1104, 0, 1600, 390)).tobytes() == result.crop((1104, 0, 1600, 390)).tobytes(),
        'alphaUnchanged': source.getchannel('A').tobytes() == result.getchannel('A').tobytes(),
        'outsideEditRectanglesRGBAExact': outside.getbbox() is None,
    }
    assert all(checks.values()), checks
    assert bbox and bbox[0] >= 24 and bbox[1] >= 58 and bbox[2] <= 1112 and bbox[3] <= 390
    snapshot_path = args.snapshot.resolve()
    snapshot = json.loads(snapshot_path.read_text(encoding='utf8'))
    entries = [dict(e) for e in snapshot['Entries'] if not e['Key'].startswith('reserved:')]
    snapshot_key_migrations = []
    for entry in entries:
        if entry['Key'] == 'planned:household-knight':
            # Older recorded roster snapshots predate the user's final name.
            entry['Key'], entry['Name'] = 'planned:champion', 'Champion'
            snapshot_key_migrations.append('planned:household-knight -> planned:champion')
    entries.sort(key=lambda e: e['Position'])
    assert len(entries) == 14 and [e['Position'] for e in entries] == list(range(14))
    catalog = (ROOT / 'ui-research/EuropeanBarracksCatalog.cs').read_text(encoding='utf8')
    labels = dict(re.findall(r'case "([^"]+)": return "([^"]+)";', catalog))
    assert labels.get('shc2:ranger') == 'Ranger'
    portrait = ROOT / 'ui-research/Assets/ranger-barracks-fullbody.png'
    preview = Image.new('RGB', (1632, 600), '#171a19')
    preview.paste(result, (16, 42), result)
    draw = ImageDraw.Draw(preview)
    def font(size, bold=False):
        return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf', size)
    draw.text((16, 8), 'OFFLINE PREVIEW — native artwork retiled; revised layout is not an in-game screenshot', font=font(19), fill='#e5e2d8')
    icon_records, caption_records = [], []
    # The seven native source images were shown at one common source-pixel scale
    # in the stock GUI. Retain that relative size in the half-width arches.
    native_scale = 68 / 133  # 2x preview pixels per extracted source pixel
    ranger_box = (52, 96)  # Current 26x48 logical runtime box at 2x preview scale.
    ranger_foot_lift = 7  # Current 3.6 logical pixels, rounded at 2x.
    for entry in entries:
        col = entry['Position']
        x, y = 16 + 22 + col * 78, 42 + 58
        key = entry['Key']
        if entry['Implemented']:
            path = portrait if key == 'shc2:ranger' else assets_dir / (key.split(':')[1] + '.png')
            icon = Image.open(path).convert('RGBA')
            # All native units share ONE scale. A narrow Pikeman must not grow
            # merely because it has more horizontal room than the Knight.
            scale = min(ranger_box[0] / icon.width, ranger_box[1] / icon.height) if key == 'shc2:ranger' else native_scale
            size = tuple(max(1, round(v * scale)) for v in icon.size)
            assert size[0] <= 68 and size[1] <= 164, (key, size)
            icon = icon.resize(size, Image.Resampling.LANCZOS)
            if not entry['Enabled']:
                icon.putalpha(icon.getchannel('A').point(lambda a: round(a * .58)))
            px, py = x + (72 - size[0]) // 2, y + 2 + 164 - size[1]
            if key == 'shc2:ranger':
                py -= ranger_foot_lift
            preview.paste(icon, (px, py), icon)
            icon_records.append({'key': key, 'source': str(path), 'sourceSHA256': sha(path),
                                 'fitPixels': list(size), 'sourceUncropped': True,
                                 'commonNativeScale': native_scale if key != 'shc2:ranger' else None,
                                 'bottomAligned': True,
                                 'footLiftLogical': 3.6 if key == 'shc2:ranger' else 0})
        # Match the source CompactCaption and centered 34x106 content grid.
        label = labels.get(key, '+')
        f = font(13 if key == 'planned:champion' else 15)
        width = draw.textlength(label, font=f)
        assert width <= 68, (key, width)
        line_y = 178 if entry['Implemented'] else 98
        draw.text((x + (72 - width) / 2, y + line_y), label, font=f, fill=(53, 42, 28))
        caption_records.append({'key': key, 'caption': label,
                                'fontLogical': 6.5 if key == 'planned:champion' else 7.5,
                                'approxSegoeWidthLogical': width / 2, 'availableLogical': 34})
        if not entry['Implemented']:
            msg = 'Spare' if key.startswith('reserved:') else 'Later'
            f = font(14)
            width = draw.textlength(msg, font=f)
            draw.text((x + (72 - width) / 2, y + 176), msg, font=f, fill=(79, 65, 44))
    # The source declares these two controls above the unchanged right panel.
    for caption, x, width, active in [('Expanded', 572, 96, True), ('Standard', 674, 110, False)]:
        px, py = 16 + 2 * x, 42 + 6
        draw.rectangle((px, py, px + width * 2, py + 46), fill=(99, 119, 70) if active else (52, 66, 47))
        f = font(22)
        tw = draw.textlength(caption, font=f)
        draw.text((px + (width * 2 - tw) / 2, py + 7), caption, font=f, fill=(244, 236, 205))
    draw.text((16, 446), 'ONE ROW · 14 native niches · no reserved slots · one scale for native portraits', font=font(19), fill='#dfd9c8')
    live = [e for e in entries if e['Implemented']]
    for i, entry in enumerate(live):
        text = f"{entry['Name']}: {entry['GoldCost']} gold / {entry['EquipmentRequirementCount']} equipment"
        draw.text((16 + (i % 4) * 404, 483 + (i // 4) * 30), text, font=font(17), fill='#b5bfb8')
    draw.text((16, 557), 'Order/prices/availability: recorded HUD snapshot. Card positions measured in 0.2.5 Noesis. Equipment controls omitted.', font=font(17), fill='#b5bfb8')
    preview_path = out_dir / 'native-expanded-preview.png'
    preview.save(preview_path)
    preview.crop((16, 42, 1616, 432)).resize((800, 195), Image.Resampling.LANCZOS).save(out_dir / 'native-expanded-preview-logical.png')
    result.resize((800, 195), Image.Resampling.LANCZOS).save(out_dir / 'native-expanded-logical-size.png')
    proof = {'source': str(source_path), 'sourceSHA256': sha(source_path), 'output': str(output),
             'outputSHA256': sha(output), 'dimensions': list(result.size), 'modifiedRectangle': list(changed_box),
             'actualRGBDifferenceBounds': bbox, 'checks': checks,
             'method': 'native head/body/plinth crop-resize-tile plus adjacent native recess shadow copy; no generated artwork',
             'firstRecessShadow': {'sourceRect': shadow_source, 'targetRect': shadow_target,
                                   'sourceIsNative': True, 'outerFrameUnchanged': True},
             'sourceSlices': slices, 'tiles': tiles, 'snapshot': str(snapshot_path), 'snapshotSHA256': sha(snapshot_path),
             'snapshotKeyMigrationsForPreviewOnly': snapshot_key_migrations,
             'snapshotProvides': ['order', 'gold', 'equipmentCount', 'availability'],
             'revisedGeometryMeasuredInSnapshot': bool(snapshot.get('LayoutMeasured') and
                                                       snapshot.get('BoundsInsideNativePanel')),
             'previewIsNotScreenshot': True,
             'rows': 1, 'columns': 14, 'reservedSlots': 0, 'cardLogical': [36, 108], 'portraitViewportLogical': [34, 82],
             'commonNativeScaleLogicalPerSourcePixel': 34 / 133, 'rangerDisplayBoxLogicalRounded': [26, 48],
             'rangerFootLiftLogical': 3.6,
             'portraitSourceCropping': False, 'portraitBottomAligned': True,
             'icons': icon_records, 'preview': str(preview_path), 'captions': caption_records,
             'captionSource': 'CompactCaption from current C#: live y88/font7.5; planned y48/font7.5, Later/Spare y87/font7; full names in hover/detail.',
             'rightDetailNotReconstructed': True,
             'note': 'Ranger card uses the approved full-body outlined AI edit of a donor render, at the current rounded display size and foot lift. Native icons retain their original relative dimensions at one scale; all portraits retain their complete source images. Compact selected-unit detail is not drawn or modified.'}
    (out_dir / 'provenance.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
    (out_dir / 'README.md').write_text('''# Native Barracks artwork expansion

This is a deterministic edit of the locally extracted native Barracks background,
not AI-generated art. `scripts/build-native-barracks.py` creates exactly ONE ROW
of fourteen arched niches from the original seven-column artwork. There are no
reserved slots. The head and plinth retain their proportions at 78/156 scale. Only the straight body/jamb
section is extended to span the native full-height recruitment row. No second
row or intermediate horizontal divider exists.

The source and output are 1600 × 390 RGBA. All source alpha bytes, the battlements
above y58, and both outer stone jambs (x<24 and x>=1104) are exact. The right
panel at x>=1124 is exact. In the equipment area, only the interior of the first
lower recess (x33..138, y287..389) changes: it receives the complete soft shadow
and stone texture copied from the adjacent native recess. Its frame and rail stay exact.
Checks, hashes, source rectangles and all fourteen destination positions are in
`provenance.json`.

The offline preview uses the recorded HUD snapshot for order, price, equipment
count and availability. Revised geometry was measured in the 0.2.5 Noesis test: cards at
(11+39*column, 29), 36 × 108 logical units. Complete native portraits fit
one source-pixel scale (34/133 logical pixels per extracted source pixel) in a
34 × 82 viewport. Native feet share a baseline, and no portrait is cropped. Ranger uses
its current rounded 26 × 48 logical display box with a 3.6-pixel foot lift. Its approved
full-body outlined AI edit is derived from a donor render and postprocessed by
`scripts/process-ranger-ai15-icon.py`. Both boots, both weapons and both hands
are retained. The compact selected-unit detail remains separate. Planned slots
show the actual CompactCaption plus Later; their full names
belong in hover/detail. Live caption y88/font7.5, planned y48/font7.5, status
y87/font7 match the new source. Segoe approximation fits all captions inside the
34-logical-pixel text area, but actual Noesis font rasterization remains unverified.
The source's Expanded and
Standard tabs are drawn above the native right panel. The preview does not draw
the retained stock equipment controls or reconstruct the current right-hand
detail/hover state. It is not a Noesis/game screenshot. Actual UI text rendering
and interaction still require runtime/manual QA.

Reproduce from the repository root with the bundled Python interpreter:

```powershell
python scripts/build-native-barracks.py --snapshot output/headless-tests/maps/ranger-recruitment-dd46c45ac0914025bcd888118326e618.map.hud.json
```

No game, renderer, runtime C# or installed files are modified by this script.
''', encoding='utf8')
    print(json.dumps({'image': str(output), 'sha256': sha(output), 'preview': str(preview_path), 'checks': checks}))


if __name__ == '__main__':
    main()
