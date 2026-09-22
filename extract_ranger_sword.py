"""Extract the actual donor SWORD asset and its declared diffuse texture only."""
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parent
DEST=ROOT/'source-assets'
names=['meshes/props/weapons/crusader_lord_sword.high.model',
       'meshes/props/weapons/crusader_lord_sword.high.model_data/materials.xml']
with zipfile.ZipFile(ROOT/'output/shc2-assets.zip') as archive:
    for name in names:
        path=DEST/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(archive.read(name));print(path)
texture='textures/characters/crusader_swordsman/crusader_swordsman.colour.dds'
with zipfile.ZipFile('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader 2/assets/textures.high.pak') as archive:
    path=DEST/texture;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(archive.read(texture));print(path)
