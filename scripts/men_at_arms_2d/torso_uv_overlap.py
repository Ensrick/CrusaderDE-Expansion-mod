"""Offline exact UV occupancy of the Man-at-Arms 180-face tunic component."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw

here=Path(__file__).resolve().parents[2]/'output/shc2-men-at-arms/uv-guide-v1'
m=json.loads((here/'man_of_arms-model.json').read_text())
v=np.array(m['positions']);uv=np.array(m['uv']);tri=np.array(m['indices']).reshape(-1,3)
assert len(tri)==1693
size=1024
normals=[]
for t in tri:
    a,b,c=v[t];normal=np.cross(b-a,c-a);normal/=np.linalg.norm(normal)
    normals.append(normal)
normals=np.array(normals)
ids={'tunic_front':[],'tunic_back':[],'tunic_edge':[],
     'other':list(range(0,928))+list(range(1108,1693))}
for i in range(928,1108):
    ny=normals[i,1]
    ids['tunic_front' if ny<-0.25 else 'tunic_back' if ny>0.25 else 'tunic_edge'].append(i)

def mask(face_ids):
    im=Image.new('L',(size,size),0);draw=ImageDraw.Draw(im)
    for i in face_ids:
        pts=[(round(uv[j,0]*size),round(uv[j,1]*size)) for j in tri[i]]
        draw.polygon(pts,fill=255)
    return np.array(im)>0
arrays={name:mask(indices) for name,indices in ids.items()}
report={'groups':{},'overlap':{}}
for name,indices in ids.items():
    a=arrays[name];ys,xs=np.where(a)
    report['groups'][name]={'faceCount':len(indices),'pixelCount':int(a.sum()),
        'pixelBoundsXY':[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]}
names=list(ids)
for i,a in enumerate(names):
    for b in names[i+1:]:
        report['overlap'][f'{a} x {b}']=int((arrays[a]&arrays[b]).sum())

base=np.array(Image.open(here.parent/'2d-sources-v1/man_of_arms-unaltered-decode.png').convert('RGB')).copy()
colors={'tunic_front':(246,70,70),'tunic_back':(63,99,245),'tunic_edge':(247,205,72),'other':(100,100,100)}
out=base.astype(np.float32)
for group in ('other','tunic_edge','tunic_back','tunic_front'):
    sel=arrays[group]
    out[sel]=out[sel]*0.45+np.array(colors[group])*0.55
Image.fromarray(out.clip(0,255).astype('uint8')).save(here/'torso-face-uv-overlay.png')
for group in ('tunic_front','tunic_back','tunic_edge'):
    Image.fromarray((arrays[group]*255).astype('uint8')).save(here/f'{group}-uvmask.png')
(here/'torso-overlap.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
