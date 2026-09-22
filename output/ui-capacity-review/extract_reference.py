"""Read-only extraction of the local game's Noesis atlas crops for an offline UI study."""
from pathlib import Path
import sys, json, hashlib, xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.deps'))
import UnityPy
from PIL import Image

OUT = Path(__file__).resolve().parent
ASSETS = OUT / 'assets'
ASSETS.mkdir(exist_ok=True)
XAML = ROOT / 'vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/resources/xaml/Assets/GUI/Sprites/UI-MasterAtlas.xaml'
GAME = Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/globalgamemanagers.assets')
ns = '{http://schemas.microsoft.com/winfx/2006/xaml}'
rects = {node.attrib[ns+'Key']: tuple(map(int, node.attrib['SourceRect'].split(',')))
         for node in ET.parse(XAML).getroot() if 'SourceRect' in node.attrib}
env = UnityPy.load(str(GAME))
texture = next(o.read() for o in env.objects if o.type.name == 'Texture2D' and o.peek_name() == 'UI-MasterAtlas')
atlas = texture.image.convert('RGBA')
names = ['Archer', 'Spearman', 'Maceman', 'Crossbowman', 'Pikeman', 'Swordsman', 'Knight']
wanted = {'barracks-background': 'UI-HUD 005', 'stone-barracks': 'UI-Buildings C009'}
wanted.update({name.lower(): f'UI-Buttons O{1+i*3:03d}' for i,name in enumerate(names)})
records = []
for label,key in wanted.items():
    x,y,w,h = rects[key]
    atlas.crop((x,y,x+w,y+h)).save(ASSETS / (label+'.png'))
    records.append(dict(name=label, key=key, sourceRect=[x,y,w,h], source=str(GAME), texture=texture.m_Name))
ranger_source = ROOT / 'runtime-research/RangerPrototype/Assets/ranger-icon.png'
if not ranger_source.exists():
    ranger_source = ROOT / 'output/pre-overnight-install/Assets/ranger-icon.png'
source_hash = hashlib.sha256(ranger_source.read_bytes()).hexdigest()
ranger = Image.open(ranger_source).convert('RGBA')
ranger.save(ASSETS / 'ranger.png')
records.append(dict(name='ranger', source=str(ranger_source), sha256=source_hash,
                    note='Unmodified existing prototype icon, not a native recruitment portrait.'))
# The existing 96x96 icon includes substantial transparent canvas and a faint
# ground shadow. Derive a UI-study-only crop around the solid character, keeping
# a two-pixel edge guard and the original pixels/aspect ratio. No source write.
body_bounds = ranger.getchannel('A').point(lambda a: 255 if a >= 230 else 0).getbbox()
assert body_bounds is not None
left,top,right,bottom = body_bounds
preview_bounds = (max(0,left-2),max(0,top-2),min(ranger.width,right+2),min(ranger.height,bottom+2))
ranger.crop(preview_bounds).save(ASSETS / 'ranger-preview.png')
records.append(dict(name='ranger-preview', source=str(ranger_source), sourceSha256=source_hash,
                    sourceSize=list(ranger.size), bodyAlphaThreshold=230, bodyBounds=list(body_bounds),
                    cropBounds=list(preview_bounds), edgeGuardPixels=2,
                    note='Offline illustrative portrait only: trim empty canvas/faint shadow; uniformly fit the same portrait area as native units. Compact cards crop the top 62% just like the native portraits. Source icon unchanged.'))
assert hashlib.sha256(ranger_source.read_bytes()).hexdigest() == source_hash
(OUT / 'reference-assets.json').write_text(json.dumps(records, indent=2), encoding='utf8')
print(json.dumps({'extracted': len(records), 'atlas': atlas.size, 'output': str(ASSETS)}))
