"""Offline bind-pose body/UV inspection; no Blender, game, or desktop use."""
from pathlib import Path
from collections import Counter, defaultdict
import json
import numpy as np
from PIL import Image, ImageDraw

root=Path(__file__).resolve().parents[2]
here=root/'output/shc2-men-at-arms/uv-guide-v1'
model=json.loads((here/'man_of_arms-model.json').read_text())
vertices=np.array(model['positions'],dtype=np.float64)
uv=np.array(model['uv'],dtype=np.float64)
tri=np.array(model['indices'],dtype=int).reshape(-1,3)
texture=Image.open(root/'output/shc2-men-at-arms/2d-sources-v1/man_of_arms-unaltered-decode.png').convert('RGB')
tex=np.array(texture)
size=850
scale=3.3
xmid=size//2
ground=size-40

def point(p):
    return (int(xmid+p[0]*scale), int(ground-p[2]*scale))

for side in (-1,+1):
    canvas=Image.new('RGB',(size,size),(44,44,46))
    draw=ImageDraw.Draw(canvas)
    ordered=sorted(range(len(tri)),key=lambda k:side*vertices[tri[k],1].mean())
    for faceid in ordered:
        indices=tri[faceid]
        pts=[point(vertices[v]) for v in indices]
        faceuv=uv[indices].mean(axis=0)
        px=int(max(0,min(1023,faceuv[0]*1024)))
        py=int(max(0,min(1023,faceuv[1]*1024)))
        color=tuple(int(x) for x in tex[py,px])
        draw.polygon(pts,fill=color)
    name='view-from-minus-y.png' if side==-1 else 'view-from-plus-y.png'
    canvas.save(here/name)

# Classify triangle by its dominant weighted bone and share of each bone.
face_bone=[]
for face in tri:
    totals=defaultdict(float)
    for v in face:
        for bone,weight in model['weights'][int(v)]:
            totals[int(bone)]+=float(weight)/3
    face_bone.append(max(totals,key=totals.get))

bands={
    'head_skin':lambda p: p[2]>170 and abs(p[0])<27,
    'torso':lambda p: 95<p[2]<185 and abs(p[0])<42,
    'arms':lambda p: 75<p[2]<185 and abs(p[0])>=42,
    'legs':lambda p: 0<p[2]<105 and abs(p[0])<50,
}
def stats(ids):
    if not ids:return None
    alluv=uv[tri[ids].flatten()]
    pos=vertices[tri[ids].flatten()]
    return {'faces':len(ids),'uvBounds':[alluv.min(axis=0).tolist(),alluv.max(axis=0).tolist()],
            'uvCentroid':alluv.mean(axis=0).tolist(),
            'xyzBounds':[pos.min(axis=0).tolist(),pos.max(axis=0).tolist()],
            'bones':Counter(model['bones'][face_bone[i]][0] for i in ids)}

report={'vertices':len(vertices),'triangles':len(tri),'views':{},'bands':{}}
for side in (-1,+1):
    report['views']['plus_y' if side==1 else 'minus_y']={}
    for band,predicate in bands.items():
        ids=[]
        for i,t in enumerate(tri):
            p=vertices[t].mean(axis=0)
            a,b,c=vertices[t]
            n=np.cross(b-a,c-a)
            if predicate(p) and n[1]*side>0:ids.append(i)
        report['views']['plus_y' if side==1 else 'minus_y'][band]=stats(ids)

for band,predicate in bands.items():
    ids=[i for i,t in enumerate(tri) if predicate(vertices[t].mean(axis=0))]
    report['bands'][band]=stats(ids)

(here/'projection-diagnostics.json').write_text(json.dumps(report,indent=2,default=lambda o:dict(o))+'\n')
print('Wrote',here/'view-from-minus-y.png',here/'view-from-plus-y.png',here/'projection-diagnostics.json')
