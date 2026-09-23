"""Map projected front chest locations to source UV/texture without 3D tools."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw

here=Path(__file__).resolve().parents[2]/'output/shc2-men-at-arms/uv-guide-v1'
m=json.loads((here/'man_of_arms-model.json').read_text())
v=np.array(m['positions']);uv=np.array(m['uv']);tri=np.array(m['indices']).reshape(-1,3)
tex=np.array(Image.open(here.parent/'2d-sources-v1/man_of_arms-unaltered-decode.png').convert('RGBA'))
assert len(tri)==1693
front=[]
for i in range(928,1108):
    a,b,c=v[tri[i]]
    n=np.cross(b-a,c-a);n=n/np.linalg.norm(n)
    if n[1]<-0.25:front.append(i)

def lookup(x,z):
    candidates=[]
    for i in front:
        ids=tri[i]; pts=v[ids];ab=pts[1,[0,2]]-pts[0,[0,2]];ac=pts[2,[0,2]]-pts[0,[0,2]]
        det=ab[0]*ac[1]-ab[1]*ac[0]
        if abs(det)<1e-6:continue
        p=np.array([x,z])-pts[0,[0,2]]
        w1=(p[0]*ac[1]-p[1]*ac[0])/det
        w2=(ab[0]*p[1]-ab[1]*p[0])/det
        w0=1-w1-w2
        if min(w0,w1,w2)<-1e-5:continue
        weights=np.array([w0,w1,w2]); y=float(weights@pts[:,1]); uvpt=weights@uv[ids]
        candidates.append((y,i,uvpt))
    if not candidates:return None
    y,i,uvpt=min(candidates,key=lambda item:item[0])
    px=np.clip(np.floor(uvpt*1024).astype(int),0,1023)
    return {'face':i,'frontY':round(y,3),'uv':[round(float(q),5) for q in uvpt],
            'textureXY':px.tolist(),'rgba':tex[px[1],px[0]].tolist()}

xs=list(range(-20,21,5));zs=list(range(115,181,5))
samples={str(z):{str(x):lookup(x,z) for x in xs} for z in zs}
(here/'front-chest-world-to-uv.json').write_text(json.dumps({'coordinateSystem':
     'model bind pose; x width, z height, front faces have normal y<-.25; nearest front y selected',
     'sampleGrid':samples},indent=2)+'\n')
for z in sorted(zs,reverse=True):
    print('z',z,' '.join(f'{x:+3d}:{samples[str(z)][str(x)]["textureXY"] if samples[str(z)][str(x)] else "----"}' for x in xs))

# Orthographic front projection of the unmodified source, sampled per model
# pixel with exact projected triangle barycentrics and source UVs. This makes
# leather strap/chest location visible rather than one flat color per face.
scale=3.2; width=600; height=800; cx=300; ground=760
arr=np.zeros((height,width,3),dtype='uint8');arr[:]=(45,45,47)
zbuf=np.full((height,width),np.inf)
for i in front:
    ids=tri[i];pts=v[ids]
    screen=np.stack([cx+pts[:,0]*scale,ground-pts[:,2]*scale],axis=1)
    xmin=max(0,int(np.floor(screen[:,0].min())));xmax=min(width-1,int(np.ceil(screen[:,0].max())))
    ymin=max(0,int(np.floor(screen[:,1].min())));ymax=min(height-1,int(np.ceil(screen[:,1].max())))
    if xmin>xmax or ymin>ymax:continue
    yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
    a,b,c=screen;ab=b-a;ac=c-a;det=ab[0]*ac[1]-ab[1]*ac[0]
    if abs(det)<1e-6:continue
    dx=xx+.5-a[0];dy=yy+.5-a[1]
    w1=(dx*ac[1]-dy*ac[0])/det;w2=(ab[0]*dy-ab[1]*dx)/det;w0=1-w1-w2
    depth=w0*pts[0,1]+w1*pts[1,1]+w2*pts[2,1]
    inside=(w0>=-1e-5)&(w1>=-1e-5)&(w2>=-1e-5)
    zlocal=zbuf[ymin:ymax+1,xmin:xmax+1]
    selected=inside&(depth<zlocal)
    if not np.any(selected):continue
    uvpoints=w0[...,None]*uv[ids[0]]+w1[...,None]*uv[ids[1]]+w2[...,None]*uv[ids[2]]
    tx=np.clip((uvpoints[...,0]*1024).astype(int),0,1023)
    ty=np.clip((uvpoints[...,1]*1024).astype(int),0,1023)
    region=arr[ymin:ymax+1,xmin:xmax+1]
    region[selected]=tex[ty[selected],tx[selected],:3]
    zlocal[selected]=depth[selected]
canvas=Image.fromarray(arr)
canvas.save(here/'front-tunic-texture-projection.png')
