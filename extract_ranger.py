"""Extract only Ranger and animation-reference inputs from the user's installation."""
from pathlib import Path
import zipfile
import re

root = Path(__file__).resolve().parent
dest = root / 'source-assets'
dest.mkdir(exist_ok=True)

def save(name, data):
    path = (dest / name).resolve()
    if not path.is_relative_to(dest.resolve()):
        raise ValueError(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

with zipfile.ZipFile(root / 'output/shc2-assets.zip') as z:
    for name in z.namelist():
        low = name.lower()
        if ('/ranger/' in low or 'ranger_bow' in low or low.startswith('meshes/projectiles/arrow.high.model') or
            low.startswith('definitions/') and low.endswith('.xml') or
            low.startswith('animations/characters/soldier_master') or
            low.startswith('animations/characters/worker_master')):
            if not name.endswith('/'):
                save(name, z.read(name))

pak = Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader 2/assets/textures.high.pak')
with zipfile.ZipFile(pak) as z:
    for name in z.namelist():
        if '/ranger/' in name.lower() or 'ranger_bow' in name.lower() or name.lower() == 'textures/props/weapons.colour.dds':
            save(name, z.read(name))
            print(name)

for path in sorted((dest / 'definitions').glob('*.xml')):
    text = path.read_text(encoding='utf-8-sig')
    for m in list(re.finditer('ranger', text, re.I))[:4]:
        print(path.name, text[max(0,m.start()-100):m.start()+250])
