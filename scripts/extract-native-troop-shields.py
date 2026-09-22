"""Read-only extraction + measurement of the native troop-selection shield sprites.

HUD_Troops.xaml gives every *Selected button Sprite1=UI-Buttons K<odd>, Sprite2/3=K<even>,
all at 45x86 logical. Each sprite is one image containing BOTH the stone shield frame and
the unit figure, so a mod that replaces the sprite loses the shield (GUI-01) and a
full-body image uniform-fit to 45x86 dwarfs the native figure (GUI-03).

The frame is identical across units, so differencing two shields isolates the figure
region. That measured region is what a custom unit's overlay must occupy.

  python scripts/extract-native-troop-shields.py

Writes output/native-troop-shields/{*.png, measurements.json}. Reads the game files only.
"""
from pathlib import Path
import sys, os, json, hashlib
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]

# The vendored .deps tree carries CPython 3.12 native extensions (_brotli, lz4), so it
# only imports on 3.12. On any other interpreter, point UNITYPY_DEPS at a directory
# holding UnityPy + Pillow built for it:
#   py -3 -m pip install --target <dir> UnityPy pillow
# Falls back to .deps so the original 3.12 route keeps working unchanged.
_deps = os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps')
sys.path.insert(0, _deps)

import UnityPy
from PIL import Image, ImageChops

OUT = ROOT / 'output/native-troop-shields'
XAML = ROOT / ('vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/'
               'FBCB9319/resources/xaml/Assets/GUI/Sprites/UI-MasterAtlas.xaml')
GAME = Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition'
            '/Stronghold Crusader Definitive Edition_Data/globalgamemanagers.assets')
NS = '{http://schemas.microsoft.com/winfx/2006/xaml}'

# From HUD_Troops.xaml. normal = Sprite1 (odd), hover = Sprite2/Sprite3 (odd+1).
# Named entries are the European Barracks units the Ranger sits beside; the rest are
# dumped under their atlas code so a background-plate estimate can use all 34 troops.
BUTTONS = {
    'archer':      ('K023', 'K024'),
    'spearman':    ('K001', 'K002'),
    'maceman':     ('K003', 'K004'),
    'crossbowman': ('K005', 'K006'),
    'pikeman':     ('K025', 'K026'),
    'swordsman':   ('K007', 'K008'),
    'knight':      ('K027', 'K028'),
}
_named = {codes[0] for codes in BUTTONS.values()}
for _i in range(1, 68, 2):
    _code = f'K{_i:03d}'
    if _code not in _named:
        BUTTONS[_code.lower()] = (_code, f'K{_i + 1:03d}')
BUTTON_LOGICAL = (45, 86)   # Button Width/Height in HUD_Troops.xaml


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rects = {n.attrib[NS + 'Key']: tuple(map(int, n.attrib['SourceRect'].split(',')))
             for n in ET.parse(XAML).getroot() if 'SourceRect' in n.attrib}
    env = UnityPy.load(str(GAME))
    texture = next(o.read() for o in env.objects
                   if o.type.name == 'Texture2D' and o.peek_name() == 'UI-MasterAtlas')
    atlas = texture.image.convert('RGBA')

    images, records = {}, []
    for label, (normal, hover) in BUTTONS.items():
        for state, code in (('normal', normal), ('hover', hover)):
            key = 'UI-Buttons ' + code
            if key not in rects:
                raise SystemExit('Atlas key missing: ' + key)
            x, y, w, h = rects[key]
            crop = atlas.crop((x, y, x + w, y + h))
            name = f'{label}-{state}.png'
            crop.save(OUT / name)
            images[(label, state)] = crop
            records.append({'unit': label, 'state': state, 'key': key,
                            'sourceRect': [x, y, w, h], 'size': list(crop.size),
                            'file': name,
                            'sha256': hashlib.sha256((OUT / name).read_bytes()).hexdigest()})

    # The stone frame is shared; whatever differs between two units is figure.
    base = images[('archer', 'normal')]
    figure_boxes = {}
    for label in BUTTONS:
        if label == 'archer':
            continue
        other = images[(label, 'normal')]
        if other.size != base.size:
            continue
        diff = ImageChops.difference(base.convert('RGB'), other.convert('RGB')).convert('L')
        mask = diff.point(lambda v: 255 if v > 24 else 0)
        box = mask.getbbox()
        if box:
            figure_boxes[label] = box

    if not figure_boxes:
        raise SystemExit('No usable difference pairs; cannot measure the figure region.')
    # Union across pairs: the area any unit figure can occupy inside the frame.
    lefts, tops, rights, bottoms = zip(*figure_boxes.values())
    union = (min(lefts), min(tops), max(rights), max(bottoms))
    sw, sh = base.size
    sx, sy = BUTTON_LOGICAL[0] / sw, BUTTON_LOGICAL[1] / sh
    logical = [round(union[0] * sx, 2), round(union[1] * sy, 2),
               round((union[2] - union[0]) * sx, 2), round((union[3] - union[1]) * sy, 2)]

    result = {
        'buttonLogical': list(BUTTON_LOGICAL),
        'spriteSize': list(base.size),
        'figureBoxBySourceUnit': {k: list(v) for k, v in figure_boxes.items()},
        'figureUnionSourcePx': list(union),
        'figureUnionLogical': {'x': logical[0], 'y': logical[1],
                               'width': logical[2], 'height': logical[3]},
        'sprites': records,
        'note': ('figureUnion is measured by differencing the Archer shield against other '
                 'unit shields; the shared stone frame cancels out. Logical values are scaled '
                 'to the 45x86 button from HUD_Troops.xaml.'),
    }
    (OUT / 'measurements.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps({k: result[k] for k in
                      ('buttonLogical', 'spriteSize', 'figureUnionSourcePx', 'figureUnionLogical')}, indent=2))
    for k, v in figure_boxes.items():
        print(f'  diff vs {k:12} -> {v}')


if __name__ == '__main__':
    main()
