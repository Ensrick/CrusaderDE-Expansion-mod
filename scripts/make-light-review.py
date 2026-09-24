"""ART-15 review sheet: native Archer | installed Ranger | relit candidate, per facing.

For each of the 8 native facings, one row: the native DE Archer's walk frame, then the installed
Ranger (`ranger-archercolour-01`) and the candidate in the same native facing (donor direction
(3 - native) % 8). The walk comes first, then the full-draw frame. Everything is shown at 3x
nearest-neighbour and at 1x game scale, on one neutral ground colour.

  py -3.13 scripts/make-light-review.py [--new output/candidates/ranger-bowdraw-light-01]
"""
from pathlib import Path
import argparse, json
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--native', type=Path, default=ROOT / 'output/color-detail-review/native-military')
p.add_argument('--old', type=Path, default=ROOT / 'output/candidates/ranger-archercolour-01')
p.add_argument('--new', type=Path, default=ROOT / 'output/candidates/ranger-bowdraw-light-01')
p.add_argument('--out', type=Path)
args = p.parse_args()
out = args.out or args.new / 'review' / 'lighting-review.png'
out.parent.mkdir(parents=True, exist_ok=True)
BG = (190, 188, 178)
F = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 15)
B = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 20)


def frames(c):
    m = json.loads((c / 'frames' / 'frames.json').read_text())
    return {f['key']: c / 'frames' / f['image'] for f in m['frames']}


old, new = frames(args.old), frames(args.new)


def fit(path, box=None):
    im = Image.open(path).convert('RGBA')
    if box:
        im = im.crop(box)
    bb = im.getchannel('A').getbbox()
    im = im.crop((bb[0] - 4, bb[1] - 4, bb[2] + 4, bb[3] + 4))
    t = Image.new('RGBA', im.size, BG + (255,))
    t.alpha_composite(im)
    return t.convert('RGB')


def canvas_crop(path):
    im = Image.open(path)
    o = (im.width - 256) // 2
    return (o, o, o + 256, o + 256)


rows = []
for n in range(8):
    d = (3 - n) % 8
    tiles = [('native Archer', fit(args.native / f'body_archer-{n}.png'))]
    for tag, src in (('installed', old), ('new light', new)):
        for key in (f'walk_01_d{d:02d}_f00', f'release_native_d{d:02d}_f04'):
            tiles.append((f'{tag} {key.split("_d")[0]}', fit(src[key], canvas_crop(src[key]))))
    rows.append((n, d, tiles))

H = 0
cells = []
for n, d, tiles in rows:
    big = [(lab, t.resize((t.width * 3, t.height * 3), Image.NEAREST), t) for lab, t in tiles]
    # The native Archer is authored at PPU64 against our PPU82, so match its height to the
    # Ranger walk tile for a like-for-like look at the shading.
    lab, b, small = big[0]
    k = big[1][1].height / b.height
    big[0] = ('native Archer*', small.resize((round(small.width * 3 * k), round(small.height * 3 * k)), Image.NEAREST), small)
    h = max(b.height for _, b, _ in big) + 50
    cells.append((n, d, big, h))
    H += h
W = 20 + sum(b.width + 10 for _, b, _ in cells[0][2]) + 200
sheet = Image.new('RGB', (max(W, 1800), H + 60), (255, 255, 255))
dr = ImageDraw.Draw(sheet)
dr.text((10, 10), 'ART-15 lighting: native Archer | installed Ranger (balanced-v6) | candidate (native-v7). '
        '3x tiles, 1x inset bottom left; *native height-matched (PPU64 vs 82).', font=B, fill=(0, 0, 0))
y = 50
for n, d, big, h in cells:
    x = 10
    dr.text((x, y + 2), f'native facing {n} (donor d{d:02d})', font=F, fill=(0, 0, 0))
    for lab, b, small in big:
        dr.text((x + 2, y + 22), lab, font=F, fill=(0, 0, 0))
        sheet.paste(b, (x, y + 42))
        sheet.paste(small, (x + 2, y + 42 + b.height - small.height - 2))
        x += b.width + 10
    y += h
sheet.save(out)
print('wrote', out)
