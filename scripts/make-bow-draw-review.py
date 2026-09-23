"""ART-13/14 review sheet: installed Ranger vs the new bow/draw/gear candidate, side by side.

Rows per facing: the 17 native attack slots of one shot (draw f00-f07, aim, release f00-f07),
old on top, new below, each labelled with its native counters and source time. Then a numbers
panel (stave width, length, rest and full-draw bend, draw frames) and a brightness panel for the
bow, the back quiver with its arrows and the sheathed sword, measured inside flat part-ID masks
from scripts/render-part-masks.py so the numbers cover only that part's visible pixels.

  py -3.13 scripts/make-bow-draw-review.py --old output/candidates/ranger-archercolour-01 \
      --new output/candidates/ranger-bowdraw-01 --masks-old <dir> --masks-new <dir>
"""
from pathlib import Path
import argparse, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--old', type=Path, default=ROOT / 'output/candidates/ranger-archercolour-01')
p.add_argument('--new', type=Path, default=ROOT / 'output/candidates/ranger-bowdraw-01')
p.add_argument('--masks-old', type=Path, required=True)
p.add_argument('--masks-new', type=Path, required=True)
p.add_argument('--plan', type=Path, default=ROOT / 'output/draw-pacing-plan.json')
p.add_argument('--out', type=Path)
args = p.parse_args()
out = args.out or args.new / 'review' / 'bow-draw-gear-review.png'
out.parent.mkdir(parents=True, exist_ok=True)

FACINGS = [(0, 'front (donor d00, shooting at the camera)'), (2, 'side (donor d02)'),
           (5, 'back three-quarter (donor d05, shows the quiver)')]
SLOTS = ([(f'draw_native', i) for i in range(8)] + [('aim_native', 0)] +
         [('release_native', i) for i in range(8)])
COUNTERS = [4, 3, 2, 2, 2, 2, 2, 2, 1, 1, 2, 3, 4, 5, 1, 1, 6]
LABELS = [f'draw{i+1}' for i in range(8)] + ['aim'] + [f'rel{i+1}' for i in range(8)]
SCALE, CROP = 2, (40, 14, 216, 196)   # 176x182 around the 256-canvas figure
BG, INK, DIM = (206, 204, 196), (25, 25, 25), (95, 95, 95)
try:
    FONT = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 15)
    BOLD = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 20)
    SMALL = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 12)
except OSError:
    FONT = BOLD = SMALL = ImageFont.load_default()


def manifest(c, sub):
    m = json.loads((c / sub / 'frames.json').read_text())
    return m, {f['key']: f for f in m['frames']}


old_raw, old_frames = manifest(args.old, 'raw')
new_raw, new_frames = manifest(args.new, 'raw')
_, old_fin = manifest(args.old, 'frames')
_, new_fin = manifest(args.new, 'frames')


def tile(cand, fin, key):
    im = Image.open(cand / 'frames' / fin[key]['image']).convert('RGBA')
    if im.width != 256:
        o = (im.width - 256) // 2
        im = im.crop((o, o, o + 256, o + 256))
    t = Image.new('RGBA', im.size, BG + (255,))
    t.alpha_composite(im)
    return t.crop(CROP).resize(((CROP[2] - CROP[0]) * SCALE, (CROP[3] - CROP[1]) * SCALE), Image.NEAREST)


tw, th = (CROP[2] - CROP[0]) * SCALE, (CROP[3] - CROP[1]) * SCALE
cols = 17
W = 150 + cols * tw
sections = []

# ---- attack strips -------------------------------------------------------------------------
for d, name in FACINGS:
    sec = Image.new('RGB', (W, 40 + 2 * (th + 44)), BG)
    dr = ImageDraw.Draw(sec)
    dr.text((10, 8), f'Attack, one shot, {name}: 17 native slots', font=BOLD, fill=INK)
    for row, (label, cand, fin, raw) in enumerate((('OLD\ninstalled\narchercolour-01', args.old, old_fin, old_frames),
                                                   ('NEW\nbowdraw-01', args.new, new_fin, new_frames))):
        y = 40 + row * (th + 44)
        dr.multiline_text((10, y + th // 2 - 30), label, font=FONT, fill=INK)
        for i, (clip, s) in enumerate(SLOTS):
            key = f'{clip}_d{d:02d}_f{s:02d}'
            x = 150 + i * tw
            sec.paste(tile(cand, fin, key).convert('RGB'), (x, y))
            r = raw[key]
            src = 'bow_end' if r['sourceClip'].endswith('shoot_bow_end_01') else 'bow_01'
            dr.text((x + 4, y + th + 2), f'{LABELS[i]} x{COUNTERS[i]}', font=SMALL, fill=INK)
            dr.text((x + 4, y + th + 17), f'{src} {r["seconds"]:.3f}s', font=SMALL, fill=DIM)
    sections.append(sec)

# ---- numbers ---------------------------------------------------------------------------------
def luma(rgb):
    return rgb[..., :3].astype(float) @ np.array([.2126, .7152, .0722])


def part_stats(cand, fin, mdir, key, channel):
    idm = np.asarray(Image.open(mdir / f'{key}_id.png').convert('RGBA')).astype(int)
    im = np.asarray(Image.open(cand / 'frames' / fin[key]['image']).convert('RGBA')).astype(int)
    pure = (idm[..., channel] > 200) & (idm[..., 3] > 250) & (np.delete(idm[..., :3], channel, 2).max(2) < 40)
    pure &= im[..., 3] >= 250
    if not pure.any():
        return None
    return dict(pixels=int(pure.sum()), luma=float(luma(im)[pure].mean()),
                rgb=[round(float(v), 1) for v in im[..., :3][pure].mean(0)])


def stave_width(mdir, key):
    idm = np.asarray(Image.open(mdir / f'{key}_id.png').convert('RGBA')).astype(int)
    bowpx = (idm[..., 0] > 200) & (idm[..., 1] < 40) & (idm[..., 3] > 250)
    ys, xs = np.nonzero(bowpx)
    length = float(np.hypot(xs.max() - xs.min(), ys.max() - ys.min()))
    return bowpx.sum() / length, length


ob, nb = old_raw['settings']['bowFlex'], new_raw['settings']['bowFlex']
plan = json.loads(args.plan.read_text())['drawPacing']
ow, ol = stave_width(args.masks_old, 'idle_native_d00_f01')
nw, nl = stave_width(args.masks_new, 'idle_native_d00_f01')
# The old bake's full-draw pose is shoot_bow_end_01 at 0s with the module's physical solve; the
# ART-14 probe measured it at 31.48 deg (scripts/measure-draw-motion.py, installed parameters).
old_full = 31.48
new_full = plan['new']['bendAtPullSlots'][-1]
rows = [
    ('Stave cross-section factor (limbs / grip)', f"{ob['limbCrossSectionFactor']} / 1.00",
     f"{nb['limbCrossSectionFactor']} / {nb.get('gripCrossSectionFactor', 1.0)}"),
    ('Stave width at sprite scale, idle front (px, bow area / bow length)', f'{ow:.2f}', f'{nw:.2f}'),
    ('Strung length tip to tip (donor units; px on idle front)', f"{ob.get('strungTipSpan', ob['restStringLength']):.1f}; {ol:.0f}",
     f"{nb['strungTipSpan']:.1f}; {nl:.0f}"),
    ('Rest bend (braced, every carried/idle frame)', f"{ob['braceAngleDegrees']:.1f} deg", f"{nb['braceAngleDegrees']:.1f} deg"),
    ('Full-draw bend (last frame before the loose)', f'{old_full:.1f} deg', f'{new_full:.1f} deg'),
    ('Distinct pre-loose attack poses (of 17 slots)', f"{plan['old']['distinctPreLoosePoses']}", f"{plan['new']['distinctPreLoosePoses']}"),
    ('Frames showing the string being pulled', f"{plan['old']['posesInPull']}", f"{plan['new']['posesInPull']}"),
    ('Wood colour multiplier', ', '.join(f'{v:.2f}' for v in (1.92, 2.05, 1.74)),
     ', '.join(f'{v:.2f}' for v in nb['woodLinearRGBMultiplier'])),
]
bright_keys = [('Bow', 'idle_native_d00_f01', 0), ('Bow (side walk)', 'walk_smooth_d02_f00', 0),
               ('Quiver + arrows', 'walk_smooth_d05_f00', 1), ('Quiver + arrows (side)', 'walk_smooth_d02_f00', 1),
               ('Sheathed sword + scabbard', 'idle_native_d00_f01', 2), ('Sheathed sword (side)', 'walk_smooth_d02_f00', 2)]
bstats = []
for label, key, ch in bright_keys:
    o = part_stats(args.old, old_fin, args.masks_old, key, ch)
    n = part_stats(args.new, new_fin, args.masks_new, key, ch)
    bstats.append((label, key, o, n))
    rows.append((f'{label} luminance, {key} (0-255, part pixels)',
                 f"{o['luma']:.1f} ({o['pixels']} px)" if o else 'n/a',
                 f"{n['luma']:.1f} ({n['pixels']} px)" if n else 'n/a'))
sec = Image.new('RGB', (W, 60 + 30 * len(rows)), BG)
dr = ImageDraw.Draw(sec)
dr.text((10, 8), 'Numbers (old = installed archercolour-01, new = bowdraw-01)', font=BOLD, fill=INK)
dr.text((760, 40), 'OLD', font=FONT, fill=INK)
dr.text((1060, 40), 'NEW', font=FONT, fill=INK)
for i, (a, b, c) in enumerate(rows):
    y = 62 + 30 * i
    dr.text((10, y), a, font=FONT, fill=INK)
    dr.text((760, y), b, font=FONT, fill=INK)
    dr.text((1060, y), c, font=FONT, fill=INK)
sections.append(sec)

# ---- brightness / quiver crops at 3x ---------------------------------------------------------
keys = ['idle_native_d00_f01', 'walk_smooth_d02_f00', 'walk_smooth_d05_f00', 'walk_smooth_d04_f00',
        'release_native_d02_f04']
sec = Image.new('RGB', (W, 40 + 160 * 3 + 30), BG)
dr = ImageDraw.Draw(sec)
dr.text((10, 8), 'Bow, back quiver and sheathed sword, old | new pairs at 3x, and at game scale (1x)', font=BOLD, fill=INK)
x = 10
for key in keys:
    for cand, fin, tag in ((args.old, old_fin, 'old'), (args.new, new_fin, 'new')):
        im = Image.open(cand / 'frames' / fin[key]['image']).convert('RGBA')
        if im.width != 256:
            o = (im.width - 256) // 2
            im = im.crop((o, o, o + 256, o + 256))
        t = Image.new('RGBA', im.size, BG + (255,))
        t.alpha_composite(im)
        c = t.crop((68, 30, 188, 190))
        big = c.resize((c.width * 3, c.height * 3), Image.NEAREST)
        sec.paste(big.convert('RGB'), (x, 40))
        sec.paste(c.convert('RGB'), (x + 2, 40 + big.height - c.height - 2))
        dr.text((x + 4, 40 + big.height + 4), f'{tag} {key}', font=SMALL, fill=INK)
        x += big.width + 6
    x += 14
sections.append(sec)

H = sum(s.height for s in sections)
sheet = Image.new('RGB', (W, H), BG)
y = 0
for s in sections:
    sheet.paste(s, (0, y))
    y += s.height
sheet.save(out)
summary = dict(sheet=str(out), rows=rows, brightness=[dict(part=l, key=k, old=o, new=n) for l, k, o, n in bstats])
(out.with_suffix('.json')).write_text(json.dumps(summary, indent=2), encoding='utf8')
print(json.dumps(rows, indent=1))
print('wrote', out)
