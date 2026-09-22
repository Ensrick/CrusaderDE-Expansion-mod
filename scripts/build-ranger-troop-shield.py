"""Build the Ranger's troop-selection-HUD shield sprite from native art.

Why this exists (GUI-01 / GUI-03). In HUD_Troops.xaml every *Selected button is 45x86
logical with Sprite1 = 'UI-Buttons K<odd>' and Sprite2/Sprite3 = 'UI-Buttons K<even>'.
Each K sprite is 100x190 and contains BOTH the stone shield plate and the unit figure
painted on it - the plate is not a separate layer. So replacing Sprite1..3 with a
transparent full-body Ranger cut-out deletes the shield (GUI-01), and uniform-fitting a
112x208 full-body image into 45x86 renders the Ranger at ~45x84, far larger than the
native figure inside its plate (GUI-03).

Method:
  1. Extract every odd (normal) and even (hover) K sprite for the 34 native troop types.
  2. Per-pixel median across all normal sprites -> a clean shield plate. The frame is
     identical across units so it survives exactly; each unit paints a different part of
     the interior, so the median converges on the plate underneath. Same for hover.
  3. Measure the native ARCHER figure box as the region where the archer sprite differs
     from the plate. Ranger is an Archer carrier, so the archer's own footprint is the
     correct target - not the union over all units, which includes mounted knights.
  4. Composite the Ranger figure onto the plate, scaled to fit that box, horizontally
     centred on it and sharing its bottom baseline.

Result: output/ranger-troop-shield/ranger-troop-{normal,hover}.png, full 100x190 sprites
that include the native plate, so the runtime keeps replacing Sprite1..3 and the shield
is present. Reads game files only; writes nothing into the game or ui-research/Assets.

  py -3 scripts/build-ranger-troop-shield.py [--figure-scale 1.0] [--source <png>]
"""
from pathlib import Path
import sys, os, json, hashlib, argparse, colorsys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
_deps = os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps')
sys.path.insert(0, _deps)

import UnityPy
from PIL import Image, ImageChops, ImageFilter

OUT = ROOT / 'output/ranger-troop-shield'
XAML = ROOT / ('vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/'
               'FBCB9319/resources/xaml/Assets/GUI/Sprites/UI-MasterAtlas.xaml')
GAME = Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition'
            '/Stronghold Crusader Definitive Edition_Data/globalgamemanagers.assets')
NS = '{http://schemas.microsoft.com/winfx/2006/xaml}'
BUTTON_LOGICAL = (45, 86)
ARCHER_NORMAL, ARCHER_HOVER = 'K023', 'K024'
# 34 troop types, Sprite1 = odd, Sprite2/3 = odd+1, from HUD_Troops.xaml.
NORMAL_CODES = [f'K{i:03d}' for i in range(1, 68, 2)]
HOVER_CODES = [f'K{i:03d}' for i in range(2, 69, 2)]


def load_atlas():
    rects = {n.attrib[NS + 'Key']: tuple(map(int, n.attrib['SourceRect'].split(',')))
             for n in ET.parse(XAML).getroot() if 'SourceRect' in n.attrib}
    env = UnityPy.load(str(GAME))
    texture = next(o.read() for o in env.objects
                   if o.type.name == 'Texture2D' and o.peek_name() == 'UI-MasterAtlas')
    return texture.image.convert('RGBA'), rects


def crop(atlas, rects, code):
    key = 'UI-Buttons ' + code
    if key not in rects:
        raise SystemExit('Atlas key missing: ' + key)
    x, y, w, h = rects[key]
    return atlas.crop((x, y, x + w, y + h)), [x, y, w, h]


CLUSTER_RADIUS = 30      # L1 colour radius that counts as "the same colour"
# The plate stone is itself warm: median saturation 0.176, median red bias 14. Residue lives
# in the upper tail (p95 sat 0.51), so only flag well above the stone's own range. Restrict
# by HUE too - the leftover is tabard red, while the frame's rivets are saturated gold, and
# only inside an eroded interior so the rivets on the border are never touched.
RESIDUE_SAT = 0.42
RESIDUE_HUE = 22.0       # degrees; reddish only
INTERIOR_ERODE = 9       # px of silhouette margin protected from repair


def bare_plate(images):
    """Recover the empty shield plate from the 34 native troop shields.

    A per-pixel MEDIAN does not work: figures are centred, so wherever more than half of
    them overlap the median returns "average unit" - a red tabard ghost. The atlas has no
    empty shield to copy either (every 100x190 sprite carries a figure).

    At each pixel the samples form a tight cluster at the stone colour, from the units whose
    figure misses that pixel, plus scattered figure colours. So take the DENSEST cluster.
    Alpha is a majority vote, which drops the weapons that protrude past the plate.
    """
    w, h = images[0].size
    loaded = [im.load() for im in images]
    n = len(loaded)
    plate = Image.new('RGBA', (w, h))
    out = plate.load()
    thin = 0
    for y in range(h):
        for x in range(w):
            samples = [p[x, y] for p in loaded]
            a = sorted(s[3] for s in samples)[n // 2]
            opaque = [s[:3] for s in samples if s[3] > 128]
            if a < 128 or not opaque:
                out[x, y] = (0, 0, 0, a)
                continue
            best, best_n = None, -1
            for c in opaque:
                members = [d for d in opaque
                           if abs(c[0] - d[0]) + abs(c[1] - d[1]) + abs(c[2] - d[2]) <= CLUSTER_RADIUS]
                if len(members) > best_n:
                    best_n, best = len(members), members
            if best_n < 4:
                thin += 1
            out[x, y] = (round(sum(m[0] for m in best) / len(best)),
                         round(sum(m[1] for m in best) / len(best)),
                         round(sum(m[2] for m in best) / len(best)), a)
    return plate, thin


def repair_residue(plate):
    """Inpaint the torso residue the cluster estimate cannot clear.

    Around the torso almost every unit paints something, so too few samples ever show bare
    stone and a coloured remnant survives. The plate is smooth there, so replace remnant
    pixels by horizontal interpolation between the nearest clean stone in the same row.
    """
    w, h = plate.size
    src = plate.load()
    interior = plate.split()[3].point(lambda v: 255 if v > 128 else 0) \
                    .filter(ImageFilter.MinFilter(INTERIOR_ERODE))
    ip = interior.load()
    bad = set()
    # Deliberately a narrow rule. A row-local "warmer than this row's stone" criterion was
    # tried and is WORSE: it repaired 1,148 px instead of 116 and left a grey vertical band
    # and a dark smudge down the plate, because the interpolation source itself is partly
    # covered on those rows. Repairing less leaves a faint warm mottle the Ranger's body
    # covers, which is the better failure.
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if a < 128 or not ip[x, y]:
                continue
            hue, _light, sat = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
            hue *= 360.0
            reddish = hue <= RESIDUE_HUE or hue >= 360.0 - RESIDUE_HUE
            if sat > RESIDUE_SAT and reddish:
                bad.add((x, y))
    result = plate.copy()
    dst = result.load()
    for y in range(h):
        clean = [x for x in range(w) if src[x, y][3] >= 128 and (x, y) not in bad]
        if not clean:
            continue
        for x in range(w):
            if (x, y) not in bad or src[x, y][3] < 128:
                continue
            lo = max((k for k in clean if k < x), default=None)
            hi = min((k for k in clean if k > x), default=None)
            if lo is None and hi is None:
                continue
            if lo is None:
                pick = src[hi, y]
            elif hi is None:
                pick = src[lo, y]
            else:
                t = (x - lo) / (hi - lo)
                a_, b_ = src[lo, y], src[hi, y]
                pick = tuple(round(a_[c] * (1 - t) + b_[c] * t) for c in range(3)) + (0,)
            dst[x, y] = (pick[0], pick[1], pick[2], src[x, y][3])
    if not bad:
        return result, 0
    # Blur only the repaired pixels back into their surroundings; the rest of the plate,
    # including the frame and rivets, must stay byte-identical to the estimate.
    blurred = result.filter(ImageFilter.GaussianBlur(1.4))
    bp, dst = blurred.load(), result.load()
    for (x, y) in bad:
        c = bp[x, y]
        dst[x, y] = (c[0], c[1], c[2], src[x, y][3])
    return result, len(bad)


def body_of_source(image, fraction=0.35):
    """The Ranger art's own BODY rows, excluding a weapon held clear of the body.

    The Ranger holds its bow raised above its head, so the image's full height is not its
    body height. Matching full height to the native BODY height is what left the Ranger
    short and sitting low in the first attempt.
    """
    alpha = image.split()[3].point(lambda v: 255 if v > 40 else 0)
    w, h = alpha.size
    ap = alpha.load()
    widths = [sum(1 for x in range(w) if ap[x, y]) for y in range(h)]
    widest = max(widths) if widths else 0
    if widest <= 0:
        return (0, 0, w, h)
    rows = [y for y, v in enumerate(widths) if v >= widest * fraction]
    top, bottom = rows[0], rows[-1] + 1
    cols = [x for x in range(w) if any(ap[x, y] for y in range(top, bottom))]
    return (cols[0], top, cols[-1] + 1, bottom)


def figure_box(sprite, plate, threshold=26):
    """Where this unit's sprite departs from the bare plate = its painted figure.

    A raw getbbox() is defeated by a few stray pixels of lighting difference against the
    frame, which drags the box out to the sprite edge. Take instead the span of rows and
    columns that carry a real amount of figure, so isolated specks cannot widen it.
    """
    diff = ImageChops.difference(sprite.convert('RGB'), plate.convert('RGB')).convert('L')
    # Alpha also differs where a weapon protrudes past the plate silhouette.
    alpha = ImageChops.difference(sprite.split()[3], plate.split()[3])
    mask = ImageChops.lighter(diff, alpha).filter(ImageFilter.MedianFilter(3))
    binary = mask.point(lambda v: 255 if v > threshold else 0)
    w, h = binary.size
    px = binary.load()
    cols = [sum(1 for y in range(h) if px[x, y]) for x in range(w)]
    rows = [sum(1 for x in range(w) if px[x, y]) for y in range(h)]
    col_min = max(3, round(h * 0.02))
    row_min = max(3, round(w * 0.02))
    xs = [x for x, c in enumerate(cols) if c >= col_min]
    ys = [y for y, c in enumerate(rows) if c >= row_min]
    if not xs or not ys:
        return None, mask
    return (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1), mask


def body_box(sprite, plate, threshold=26):
    """The figure's BODY, excluding a thin weapon held clear of it.

    The archer's bow is a 1-2px shaft reaching well above the head; including it would
    make a height-matched Ranger's body taller than every native body. Rows carrying only
    a sliver of figure are weapon; rows at a real fraction of the widest row are body.
    """
    full, mask = figure_box(sprite, plate, threshold)
    if not full:
        return None, mask
    binary = mask.point(lambda v: 255 if v > threshold else 0)
    px = binary.load()
    left, top, right, bottom = full
    widths = {y: sum(1 for x in range(left, right) if px[x, y]) for y in range(top, bottom)}
    widest = max(widths.values()) if widths else 0
    if widest <= 0:
        return full, mask
    body_rows = [y for y, w in widths.items() if w >= widest * 0.35]
    if not body_rows:
        return full, mask
    b_top, b_bottom = body_rows[0], body_rows[-1] + 1
    cols = {x: sum(1 for y in range(b_top, b_bottom) if px[x, y]) for x in range(left, right)}
    tallest = max(cols.values()) if cols else 0
    body_cols = [x for x, c in cols.items() if c >= max(2, tallest * 0.12)]
    b_left = body_cols[0] if body_cols else left
    b_right = (body_cols[-1] + 1) if body_cols else right
    return (b_left, b_top, b_right, b_bottom), mask


def composite(plate, figure, box, scale):
    """Match the native body's HEIGHT body-to-body, centre on its column, share its baseline.

    Height is the right criterion for a humanoid: fitting by width would key the Ranger's
    size to however far a unit holds a weapon out to the side. Both heights are measured on
    the BODY, so the Ranger's raised bow does not eat into its stature - and, like the
    native archer's bow, it is then free to reach above the top of the plate.
    """
    left, top, right, bottom = box
    fb_left, fb_top, fb_right, fb_bottom = body_of_source(figure)
    body_h = max(1, fb_bottom - fb_top)
    fit = ((bottom - top) * scale) / body_h
    fw, fh = figure.size
    size = (max(1, round(fw * fit)), max(1, round(fh * fit)))
    scaled = figure.resize(size, Image.Resampling.LANCZOS)
    # Align the Ranger's body centre/baseline to the native body's, not the whole image's.
    body_cx = ((fb_left + fb_right) / 2) * fit
    x = round((left + right) / 2 - body_cx)
    y = round(bottom - fb_bottom * fit)
    result = plate.copy()
    # A raised bow can legitimately reach above/left of the sprite; alpha_composite needs a
    # non-negative destination, so crop whatever falls outside instead of shifting the pose.
    cx, cy = max(0, -x), max(0, -y)
    if cx or cy:
        scaled = scaled.crop((cx, cy, size[0], size[1]))
    result.alpha_composite(scaled, (max(0, x), max(0, y)))
    return result, {'pastedAt': [x, y], 'pastedSize': list(size),
                    'fitScale': round(fit, 4), 'figureScale': scale,
                    'fitBasis': 'native body height, measured body-to-body',
                    'sourceBodyBox': [fb_left, fb_top, fb_right, fb_bottom],
                    'clippedAbovePlate': y < 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--figure-scale', type=float, default=1.0,
                    help='shrink/grow the Ranger inside the measured native figure box')
    ap.add_argument('--source', type=Path,
                    default=ROOT / 'ui-research/Assets/ranger-barracks-fullbody.png')
    ap.add_argument('--hover-source', type=Path,
                    default=ROOT / 'ui-research/Assets/ranger-barracks-fullbody-hover.png')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    atlas, rects = load_atlas()
    normals = [crop(atlas, rects, c)[0] for c in NORMAL_CODES]
    hovers = [crop(atlas, rects, c)[0] for c in HOVER_CODES]
    print(f'extracted {len(normals)} normal + {len(hovers)} hover native shields '
          f'({normals[0].size[0]}x{normals[0].size[1]})')

    plate_n, thin_n = bare_plate(normals)
    plate_h, thin_h = bare_plate(hovers)
    plate_n, fixed_n = repair_residue(plate_n)
    plate_h, fixed_h = repair_residue(plate_h)
    plate_n.save(OUT / 'plate-normal.png')
    plate_h.save(OUT / 'plate-hover.png')
    print(f'bare plate: normal thin={thin_n} residue-repaired={fixed_n}; '
          f'hover thin={thin_h} residue-repaired={fixed_h}')

    archer_n, rect_n = crop(atlas, rects, ARCHER_NORMAL)
    archer_h, rect_h = crop(atlas, rects, ARCHER_HOVER)
    archer_n.save(OUT / 'native-archer-normal.png')
    full_n, _ = figure_box(archer_n, plate_n)
    box_n, mask_n = body_box(archer_n, plate_n)
    box_measured_h, _ = body_box(archer_h, plate_h)
    mask_n.save(OUT / 'native-archer-figure-mask.png')
    if not box_n:
        raise SystemExit('Could not measure the native archer figure against the plate.')
    # Deliberately composite hover at the NORMAL box. The hover art is the same figure
    # relit, so an independently measured hover box only differs by mask noise - and any
    # difference would make the Ranger visibly change size/position under the cursor.
    box_h = box_n
    # The body box is derived by differencing against the recovered plate, so a change to the
    # plate estimator can quietly widen it and slide the Ranger off centre (seen: left edge
    # 30 -> 7, an 11px shift). Refuse a measurement outside the plausible range rather than
    # shipping a displaced figure.
    bw, bh_px = box_n[2] - box_n[0], box_n[3] - box_n[1]
    if not (20 <= bw <= 45 and 80 <= bh_px <= 115):
        raise SystemExit(f'Implausible native archer body box {box_n} ({bw}x{bh_px}); expected '
                         f'width 20-45 and height 80-115. The plate estimate probably regressed.')
    print(f'native archer: full figure (incl. bow)={full_n}  body={box_n} ({bw}x{bh_px})')
    print(f'  hover body measured {box_measured_h}; using the normal body box for both '
          f'so the Ranger cannot change size under the cursor')

    sx = BUTTON_LOGICAL[0] / normals[0].size[0]
    sy = BUTTON_LOGICAL[1] / normals[0].size[1]
    logical = {'x': round(box_n[0] * sx, 2), 'y': round(box_n[1] * sy, 2),
               'width': round((box_n[2] - box_n[0]) * sx, 2),
               'height': round((box_n[3] - box_n[1]) * sy, 2)}
    print(f'  -> logical inside the {BUTTON_LOGICAL[0]}x{BUTTON_LOGICAL[1]} button: {logical}')

    ranger_n = Image.open(args.source).convert('RGBA')
    ranger_h = Image.open(args.hover_source).convert('RGBA')
    ranger_n = ranger_n.crop(ranger_n.split()[3].getbbox())
    ranger_h = ranger_h.crop(ranger_h.split()[3].getbbox())

    out_n, meta_n = composite(plate_n, ranger_n, box_n, args.figure_scale)
    out_h, meta_h = composite(plate_h, ranger_h, box_h, args.figure_scale)
    out_n.save(OUT / 'ranger-troop-normal.png')
    out_h.save(OUT / 'ranger-troop-hover.png')

    side = Image.new('RGBA', (normals[0].size[0] * 4, normals[0].size[1]), (0, 0, 0, 0))
    for i, im in enumerate([archer_n, plate_n, out_n, out_h]):
        side.alpha_composite(im, (i * normals[0].size[0], 0))
    side.save(OUT / 'comparison.png')

    record = {
        'buttonLogical': list(BUTTON_LOGICAL), 'spriteSize': list(normals[0].size),
        'plateFrom': {'normalCodes': NORMAL_CODES, 'hoverCodes': HOVER_CODES,
                      'method': ('densest per-pixel colour cluster over all 34 native troop '
                                 'shields, majority alpha, torso residue inpainted'),
                      'clusterRadius': CLUSTER_RADIUS,
                      'thinPixels': {'normal': thin_n, 'hover': thin_h},
                      'residueRepaired': {'normal': fixed_n, 'hover': fixed_h}},
        'nativeArcher': {'normalKey': 'UI-Buttons ' + ARCHER_NORMAL, 'normalRect': rect_n,
                         'hoverKey': 'UI-Buttons ' + ARCHER_HOVER, 'hoverRect': rect_h,
                         'fullFigureBoxNormal': list(full_n) if full_n else None,
                         'bodyBoxNormal': list(box_n), 'bodyBoxUsedForHover': list(box_h),
                         'bodyBoxHoverMeasured': list(box_measured_h) if box_measured_h else None,
                         'bodyBoxLogical': logical},
        'rangerSource': {'normal': str(args.source.relative_to(ROOT)),
                         'hover': str(args.hover_source.relative_to(ROOT)),
                         'normalSha256': hashlib.sha256(args.source.read_bytes()).hexdigest(),
                         'trimmedNormalSize': list(ranger_n.size)},
        'composite': {'normal': meta_n, 'hover': meta_h},
        'outputs': {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
                    for name in ('ranger-troop-normal.png', 'ranger-troop-hover.png',
                                 'plate-normal.png', 'plate-hover.png')},
        'note': ('Sprite includes the native plate, so the runtime replaces Sprite1..3 with '
                 'a shield-bearing image. Sprite4 stays unset, matching HUD_Troops.xaml.'),
    }
    (OUT / 'provenance.json').write_text(json.dumps(record, indent=2), encoding='utf8')
    print('wrote', OUT)


if __name__ == '__main__':
    main()
