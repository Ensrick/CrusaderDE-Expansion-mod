"""Offline side-by-side of the Barracks card portraits: natives vs the Ranger.

Reproduces EuropeanBarracksCatalog: each portrait is drawn at its own size inside a 34x82
viewport, bottom-aligned so feet share one baseline. Native sizes are real extracted source
dimensions times the shared 34/133 scale; the Ranger is sized by body height against the
native Archer (GUI-02). Upscaled for viewing. Offline composition, NOT a game screenshot.

  py -3 scripts/preview-barracks-cards.py
"""
from pathlib import Path
import sys, os

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))
from PIL import Image, ImageDraw

ASSETS = ROOT / 'output/ui-capacity-review/assets'
OUT = ROOT / 'output/ranger-troop-shield/barracks-card-preview.png'
SCALE = 34.0 / 133.0
VIEWPORT = (34, 82)
ZOOM, PAD, LBL = 5, 10, 18

NATIVES = [('Archer', 'archer.png'), ('Spearman', 'spearman.png'), ('Pikeman', 'pikeman.png'),
           ('Swordsman', 'swordsman.png'), ('Knight', 'knight.png')]
RANGER = ROOT / 'ui-research/Assets/ranger-barracks-fullbody.png'
RANGER_NEW = (25.8, 47.9)     # GUI-02, body matched to the native Archer
RANGER_OLD = (31.0, 58.0)     # 0.2.8 and earlier


def cell(img, size):
    """Bottom-aligned inside the 34x82 viewport, Stretch=Uniform into `size`."""
    w, h = img.size
    s = min(size[0] / w, size[1] / h)
    sz = (max(1, round(w * s)), max(1, round(h * s)))
    view = Image.new('RGBA', VIEWPORT, (0, 0, 0, 0))
    view.alpha_composite(img.resize(sz, Image.Resampling.LANCZOS),
                         ((VIEWPORT[0] - sz[0]) // 2, VIEWPORT[1] - sz[1]))
    return view.resize((VIEWPORT[0] * ZOOM, VIEWPORT[1] * ZOOM), Image.Resampling.NEAREST)


def main():
    panels = []
    for label, name in NATIVES:
        im = Image.open(ASSETS / name).convert('RGBA')
        panels.append((label, cell(im, (im.size[0] * SCALE, im.size[1] * SCALE))))
    ranger = Image.open(RANGER).convert('RGBA')
    panels.append(('RANGER was', cell(ranger, RANGER_OLD)))
    panels.append(('RANGER now', cell(ranger, RANGER_NEW)))

    cw, ch = VIEWPORT[0] * ZOOM, VIEWPORT[1] * ZOOM
    sheet = Image.new('RGBA', (PAD + (cw + PAD) * len(panels), PAD + ch + LBL + PAD), (28, 26, 23, 255))
    d = ImageDraw.Draw(sheet)
    baseline = PAD + ch
    for i, (label, img) in enumerate(panels):
        x = PAD + (cw + PAD) * i
        d.rectangle([x - 1, PAD - 1, x + cw, baseline], outline=(92, 82, 68, 255))
        sheet.alpha_composite(img, (x, PAD))
        d.text((x, baseline + 3), label, fill=(228, 222, 210, 255))
    # The shared foot baseline every card aligns to.
    d.line([PAD - 4, baseline - 1, sheet.size[0] - PAD + 2, baseline - 1], fill=(150, 120, 70, 200))
    sheet.save(OUT)
    print('wrote', OUT, sheet.size)


if __name__ == '__main__':
    main()
