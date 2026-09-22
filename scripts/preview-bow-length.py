"""Side-by-side of the approved bow against a longer-limb candidate, through the draw.

ART-01 asks for a longer bow with visible flex while drawing. This renders the shoot_bow
sequence from the approved frames and from a candidate preview at the SAME scale, so the
added length and the limb bend can be judged rather than asserted.

  py -3.13 scripts/preview-bow-length.py --candidate output/ranger-bow-preview-len112

Offline composition, not a game screenshot.
"""
from pathlib import Path
import argparse, json, os, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))
from PIL import Image, ImageDraw

BG = (104, 110, 89)


def load(folder):
    return json.loads((folder / 'frames.json').read_text(encoding='utf8'))['frames']


def pick(frames, folder, clips, direction=0, limit=8):
    """The draw sequence for one facing. The approved bake and the bow preview name their
    clips differently (draw_native/release_native against bow_preview_draw/release), so the
    caller passes the right pair rather than the script guessing."""
    rows = []
    for f in frames:
        if f.get('clip') not in clips:
            continue
        if f.get('direction') != direction:
            continue
        path = folder / f['image']
        if path.exists():
            rows.append((clips.index(f['clip']), f.get('seconds', 0.0), path))
    rows.sort(key=lambda r: (r[0], r[1]))
    if len(rows) > limit:
        step = len(rows) / limit
        rows = [rows[int(i * step)] for i in range(limit)]
    return [(s, p) for _, s, p in rows]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--candidate', type=Path, required=True)
    ap.add_argument('--approved', type=Path, default=ROOT / 'output/ranger-balanced-frames')
    ap.add_argument('--zoom', type=int, default=3)
    args = ap.parse_args()

    cand_dir = (ROOT / args.candidate) if not args.candidate.is_absolute() else args.candidate
    cand_dir = cand_dir / 'bow-frames' if (cand_dir / 'bow-frames').exists() else cand_dir
    approved = pick(load(args.approved), args.approved, ['draw_native', 'release_native'])
    candidate = pick(load(cand_dir), cand_dir, ['bow_preview_draw', 'bow_preview_release'])
    if not approved or not candidate:
        raise SystemExit(f'no shoot_bow frames found (approved={len(approved)}, candidate={len(candidate)})')

    n = min(len(approved), len(candidate))
    tiles = [Image.open(p).convert('RGBA') for _, p in approved[:n]] + \
            [Image.open(p).convert('RGBA') for _, p in candidate[:n]]
    w = max(t.width for t in tiles)
    h = max(t.height for t in tiles)
    z = args.zoom
    pad, label = 6, 20
    sheet = Image.new('RGBA', (pad + n * (w * z + pad), label + 2 * (h * z + pad) + label), (*BG, 255))
    d = ImageDraw.Draw(sheet)
    for row, (frames, title) in enumerate(((approved[:n], 'approved bow'),
                                           (candidate[:n], 'longer candidate'))):
        y = label + row * (h * z + pad)
        for i, (_, p) in enumerate(frames):
            im = Image.open(p).convert('RGBA')
            im = im.resize((im.width * z, im.height * z), Image.Resampling.NEAREST)
            x = pad + i * (w * z + pad)
            sheet.alpha_composite(im, (x, y + (h * z - im.height)))
        d.text((pad, y - 15), title, fill=(235, 232, 220, 255))
    out = cand_dir.parent / 'bow-length-comparison.png'
    sheet.save(out)
    print('wrote', out, sheet.size, f'({n} poses per row)')


if __name__ == '__main__':
    main()
