"""Read-only inventory of the installed DE sprite assets."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.deps'))
import UnityPy

p = argparse.ArgumentParser()
p.add_argument('asset_file', type=Path)
p.add_argument('--group', default='body_archer')
args = p.parse_args()
env = UnityPy.load(str(args.asset_file))
print(dict(Counter(o.type.name for o in env.objects)), flush=True)
out = ROOT / 'output' / 'de-reference'
out.mkdir(parents=True, exist_ok=True)
frames = []
textures = []
for obj in env.objects:
    if obj.type.name not in ('Sprite', 'Texture2D'):
        continue
    data = obj.read()
    if args.group not in data.m_Name.lower():
        continue
    if obj.type.name == 'Texture2D':
        textures.append({'name': data.m_Name, 'width': data.m_Width, 'height': data.m_Height})
        continue
    raw = obj.read_typetree()
    frames.append({k: raw[k] for k in ('m_Name', 'm_Rect', 'm_Pivot', 'm_PixelsToUnits', 'm_Offset') if k in raw})
    if len(frames) <= 16:
        data.image.save(out / (data.m_Name + '.png'))
(out / (args.asset_file.stem + '-frames.json')).write_text(json.dumps(frames, indent=2), encoding='utf-8')
print(json.dumps({'sprites': len(frames), 'textures': textures, 'sample': frames[:1]}, indent=2), flush=True)
