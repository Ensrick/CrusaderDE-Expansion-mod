import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / 'scripts'))
import maa_props_setup as props

meshes, audit = props._import_sword()
guard = next(obj for obj in meshes if 'Box1401' in obj.name)
mesh = guard.data
parent = list(range(len(mesh.vertices)))

def root(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i

def union(a, b):
    a, b = root(a), root(b)
    if a != b:
        parent[b] = a

for poly in mesh.polygons:
    for index in list(poly.vertices)[1:]:
        union(poly.vertices[0], index)

components = defaultdict(list)
for index in range(len(mesh.vertices)):
    components[root(index)].append(index)

rows = []
for indices in components.values():
    verts = [mesh.vertices[index].co for index in indices]
    rows.append({'vertexCount': len(verts),
                 'min': [min(v[i] for v in verts) for i in range(3)],
                 'max': [max(v[i] for v in verts) for i in range(3)]})
print('COMPONENTS', json.dumps(sorted(rows, key=lambda row: -row['vertexCount'])))

bands = Counter()
for vert in mesh.vertices:
    p = vert.co
    key = ('outer' if abs(p.x)>4 else 'inner', round(p.z))
    bands[key] += 1
print('Z_BANDS',json.dumps(sorted([[a,b,c] for (a,b),c in bands.items()], key=lambda row:(row[0],row[1]))))
for label, chosen in (
    ('bar_outer', [v.co for v in mesh.vertices if abs(v.co.x)>4]),
    ('bar_all_z', [v.co for v in mesh.vertices if v.co.z > 0]),
    ('lower', [v.co for v in mesh.vertices if v.co.z < -1]),
):
    print(label, json.dumps({'count':len(chosen),'min':[min(v[i] for v in chosen) for i in range(3)],'max':[max(v[i] for v in chosen) for i in range(3)]}))
for low, high in ((0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8),(8,9),(9,11)):
    chosen = [v.co for v in mesh.vertices if low <= abs(v.co.x) < high and v.co.z > 0]
    print('X_BAND', low, high, len(chosen),
          round(min(v.z for v in chosen),3), round(max(v.z for v in chosen),3),
          round(max(v.z for v in chosen)-min(v.z for v in chosen),3),
          round(min(v.y for v in chosen),3), round(max(v.y for v in chosen),3))
for low, high in ((0,2),(2,4),(4,6),(6,8),(8,10.3)):
    chosen = [v for v in mesh.vertices if low <= abs(v.co.x) < high and v.co.z > 0]
    signs = Counter('top' if v.normal.z>0.5 else 'bottom' if v.normal.z<-.5 else 'side'
                    for v in chosen)
    print('NORMAL_Z_BAND',low,high,signs)
