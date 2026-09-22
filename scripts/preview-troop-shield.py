"""Offline side-by-side of the troop-selection button: native units vs the Ranger.

Renders each 100x190 sprite at the real 45x86 logical button size (Noesis Stretch=Uniform),
then upscales for viewing, so relative figure sizes are exactly what the game will draw.
This is an offline composition, NOT a game screenshot.

  py -3 scripts/preview-troop-shield.py
"""
from pathlib import Path
import sys, os

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))
from PIL import Image, ImageDraw

SRC = ROOT / 'output/native-troop-shields'
BUILT = ROOT / 'output/ranger-troop-shield'
OUT = BUILT / 'button-preview.png'
BUTTON = (45, 86)
ZOOM = 5
PAD = 10
LABEL_H = 18

PANELS = [
    ('Archer',      SRC / 'archer-normal.png'),
    ('Swordsman',   SRC / 'swordsman-normal.png'),
    ('Pikeman',     SRC / 'pikeman-normal.png'),
    ('bare plate',  BUILT / 'plate-normal.png'),
    ('RANGER',      BUILT / 'ranger-troop-normal.png'),
    ('RANGER hover', BUILT / 'ranger-troop-hover.png'),
]


def fit(img, box):
    """Reproduce Noesis Image Stretch=Uniform into the button rect."""
    w, h = img.size
    s = min(box[0] / w, box[1] / h)
    size = (max(1, round(w * s)), max(1, round(h * s)))
    cell = Image.new('RGBA', box, (0, 0, 0, 0))
    cell.alpha_composite(img.resize(size, Image.Resampling.LANCZOS),
                         ((box[0] - size[0]) // 2, (box[1] - size[1]) // 2))
    return cell


def main():
    cw, ch = BUTTON[0] * ZOOM, BUTTON[1] * ZOOM
    total = (PAD + (cw + PAD) * len(PANELS), PAD + ch + LABEL_H + PAD)
    sheet = Image.new('RGBA', total, (24, 22, 20, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (label, path) in enumerate(PANELS):
        if not path.exists():
            raise SystemExit('missing input: ' + str(path))
        cell = fit(Image.open(path).convert('RGBA'), BUTTON)
        cell = cell.resize((cw, ch), Image.Resampling.NEAREST)
        x = PAD + (cw + PAD) * i
        draw.rectangle([x - 1, PAD - 1, x + cw, PAD + ch], outline=(90, 80, 68, 255))
        sheet.alpha_composite(cell, (x, PAD))
        draw.text((x, PAD + ch + 4), label, fill=(226, 220, 208, 255))
    sheet.save(OUT)
    print('wrote', OUT, sheet.size)


if __name__ == '__main__':
    main()
