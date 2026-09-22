"""Contact sheet of the eight-facing Hobilar set.

Proves the SH2 donor pipeline produces a consistent turntable from genuine Granny geometry:
the same rider, horse and idle frame rendered at 45 degree steps, which is the facing layout a
DE sprite atlas needs. It is NOT a sprite set - see HOBILAR_STATUS.md for what remains.

  py -3.13 scripts/compose-hobilar-facings.py [--out <dir>]
"""
from pathlib import Path
import argparse, os, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))
from PIL import Image, ImageDraw

SRC = ROOT / 'output/sh2-hobilar/candidates'
BG = (46, 50, 42)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, default=ROOT / 'output/sh2-hobilar')
    ap.add_argument('--scale', type=float, default=0.5)
    args = ap.parse_args()

    tiles = []
    for i in range(8):
        p = SRC / f'hobilar-facing-d{i:02d}-neutral.png'
        if not p.exists():
            raise SystemExit(f'missing facing {i}: {p}')
        im = Image.open(p).convert('RGBA')
        if args.scale != 1:
            im = im.resize((round(im.width * args.scale), round(im.height * args.scale)),
                           Image.Resampling.LANCZOS)
        tiles.append((i * 45, im))

    w = max(t.width for _, t in tiles)
    h = max(t.height for _, t in tiles)
    cols, pad, lbl = 4, 10, 20
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new('RGBA', (pad + cols * (w + pad), lbl + rows * (h + pad + lbl)), (*BG, 255))
    d = ImageDraw.Draw(sheet)
    for n, (deg, im) in enumerate(tiles):
        cx, cy = n % cols, n // cols
        x = pad + cx * (w + pad)
        y = lbl + cy * (h + pad + lbl)
        sheet.alpha_composite(im, (x + (w - im.width) // 2, y))
        d.text((x, y + h + 2), f'facing {n}  ({deg} deg)', fill=(234, 230, 220, 255))
    d.text((pad, 3), 'SH2 Hobilar - eight facings, idle frame 12, neutral (untinted). '
                     'Offline render, not a game sprite set.', fill=(240, 236, 226, 255))
    args.out.mkdir(parents=True, exist_ok=True)
    dst = args.out / 'hobilar-eight-facings.png'
    sheet.convert('RGB').save(dst)
    print('wrote', dst, sheet.size)


if __name__ == '__main__':
    main()
