"""Measure safe source-art islands on installed SC2 Men-at-Arms high mesh."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw

here=Path(__file__).resolve().parents[2]/'output/shc2-men-at-arms/uv-guide-v1'
m=json.loads((here/'man_of_arms-model.json').read_text())
vertices=np.array(m['positions']); uv=np.array(m['uv']); triangles=np.array(m['indices']).reshape(-1,3)
assert len(triangles)==1693
groups={
 'boots':list(range(0,168)),
 'gloves_and_vambraces':list(range(168,836)),
 'helmet_cap':list(range(836,928)),
 'tunic':list(range(928,1108)),
 'sleeve_x_positive':list(range(1108,1202)),
 'sleeve_x_negative':list(range(1202,1296)),
 'face_skin':list(range(1296,1360)),
 'waist_sheath':list(range(1360,1404)),
 'neck_coif':list(range(1404,1501)),
 'trouser_x_negative':list(range(1501,1597)),
 'trouser_x_positive':list(range(1597,1693)),
}
def mask(ids):
    im=Image.new('L',(1024,1024));d=ImageDraw.Draw(im)
    for i in ids:d.polygon([(round(uv[j,0]*1024),round(uv[j,1]*1024)) for j in triangles[i]],fill=255)
    return np.array(im)>0
arrays={name:mask(ids) for name,ids in groups.items()}
assert sorted(i for ids in groups.values() for i in ids)==list(range(len(triangles)))
result={'sourceMesh':'installed SC2 meshes/characters/man_of_arms/man_of_arms.high.model',
        'triangleCount':len(triangles),'uvTextureSize':[1024,1024],'groups':{},'overlapPixels':{}}
for name,ids in groups.items():
    x=vertices[triangles[ids].flatten()]
    a=arrays[name];ys,xs=np.where(a)
    result['groups'][name]={'firstFace':min(ids),'lastFace':max(ids),'faces':len(ids),
       'uvBoundsXY':[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())],
       'pixelCount':int(a.sum()),'geometryBounds':{
           'min':[round(float(q),2) for q in x.min(axis=0)],
           'max':[round(float(q),2) for q in x.max(axis=0)]}}
names=list(arrays)
for i,n1 in enumerate(names):
    for n2 in names[i+1:]:
        result['overlapPixels'][f'{n1} x {n2}']=int((arrays[n1]&arrays[n2]).sum())
base=np.array(Image.open(here.parent/'2d-sources-v1/man_of_arms-unaltered-decode.png').convert('RGB')).astype(np.float32)
paint={'tunic':(225,225,105),'sleeve_x_positive':(72,195,234),'sleeve_x_negative':(35,113,221),
       'trouser_x_negative':(210,75,150),'trouser_x_positive':(127,49,161)}
for name,color in paint.items():base[arrays[name]]=base[arrays[name]]*.45+np.array(color)*.55
Image.fromarray(base.clip(0,255).astype('uint8')).save(here/'clothing-island-overlay.png')
for name,a in arrays.items():
    Image.fromarray((a*255).astype('uint8')).save(here/(name+'-uvmask.png'))
(here/'clothing-islands.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
