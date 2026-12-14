import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / 'scripts'))
import maa_props_setup as props

meshes, audit = props._import_sword()
for obj in meshes:
    if 'Box1400' in obj.name:
        normals = Counter(tuple(round(c, 1) for c in p.normal) for p in obj.data.polygons)
        print('NORMALIZED_BLADE_NORMALS', normals.most_common(25))
        print('DARK_FACE_COUNT', audit['shadowBladeFaceCount'])
