"""Preview the ART-01 bow against the approved bake, through the draw.

Compares RAW beauty renders from both bakes - like for like, before finishing - so the
difference shown is the bow itself and not the finisher's sharpening or shadow composite.

  py -3.13 scripts/preview-bow-draw.py --candidate output/candidates/ranger-bowflex-01 --out <dir>

Offline composition, not a game screenshot.
"""
from pathlib import Path
import argparse, os, sys, re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))
from PIL import Image, ImageDraw

BG = (46, 50, 42)


def series(folder, clip, direction, limit=8):
    pat = re.compile(rf'^{re.escape(clip)}_d{direction:02d}_f(\d+)\.png$')
    rows = []
    for p in sorted(folder.glob(f'{clip}_d{direction:02d}_f*.png')):
        m = pat.match(p.name)
        if m:
            rows.append((int(m.group(1)), p))
    rows.sort()
    if len(rows) > limit:
        step = len(rows) / limit
        rows = [rows[int(i * step)] for i in range(limit)]
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--candidate', type=Path, required=True)
    ap.add_argument('--approved', type=Path, default=ROOT / 'output/ranger-final-raw')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--clip', default='draw_native')
    ap.add_argument('--direction', type=int, default=0)
    ap.add_argument('--zoom', type=int, default=3)
    args = ap.parse_args()

    cand_raw = (args.candidate if args.candidate.is_absolute() else ROOT / args.candidate) / 'raw'
    appr = args.approved if args.approved.is_absolute() else ROOT / args.approved
    a = series(appr, args.clip, args.direction)
    c = series(cand_raw, args.clip, args.direction)
    n = min(len(a), len(c))
    if not n:
        raise SystemExit(f'no {args.clip} frames (approved={len(a)} candidate={len(c)})')
    a, c = a[:n], c[:n]

    tiles = [Image.open(p).convert('RGBA') for _, p in a + c]
    w = max(t.width for t in tiles)
    h = max(t.height for t in tiles)
    z, pad, lbl = args.zoom, 8, 22
    sheet = Image.new('RGBA', (pad + n * (w * z + pad), lbl + 2 * (h * z + pad) + 6), (*BG, 255))
    d = ImageDraw.Draw(sheet)
    for row, (rows_, title) in enumerate(((a, 'approved bow (current in game)'),
                                          (c, 'ART-01 candidate: 12% longer limbs + flex'))):
        y = lbl + row * (h * z + pad)
        for i, (_, p) in enumerate(rows_):
            im = Image.open(p).convert('RGBA')
            im = im.resize((im.width * z, im.height * z), Image.Resampling.NEAREST)
            x = pad + i * (w * z + pad)
            sheet.alpha_composite(im, (x, y + (h * z - im.height)))
        d.text((pad, y - 16), title, fill=(236, 232, 220, 255))
    args.out.mkdir(parents=True, exist_ok=True)
    dst = args.out / f'ranger-bow-{args.clip}-d{args.direction:02d}.png'
    sheet.convert('RGB').save(dst)
    print('wrote', dst, sheet.size, f'({n} poses per row)')


if __name__ == '__main__':
    main()
