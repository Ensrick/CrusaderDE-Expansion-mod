"""Decode the installed Actor shader's packed A/G tangent normal channels."""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parent
source=ROOT/'output/normal-map-audit/ranger.normals.dds'
out=source.parent
data=np.asarray(Image.open(source).convert('RGBA')).astype(float)/255
x=2*data[:,:,3]-1;y=2*data[:,:,1]-1
z=np.sqrt(np.maximum(0,1-x*x-y*y))
for label,sign in (('uv-flipped',1),('green-inverted',-1)):
    normal=np.stack((x,sign*y,z),axis=2)
    normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-9)
    Image.fromarray(np.rint((normal*.5+.5)*255).astype(np.uint8)).save(out/f'ranger-normal-{label}.png')
(out/'decoded-normal-metadata.json').write_text(json.dumps(dict(source=str(source),
    sha256=hashlib.sha256(source.read_bytes()).hexdigest(),channels='X=A, Y=G, positive Z reconstructed',
    uvConvention='Importer flips V; unchanged decoded Y is the first candidate, inversion retained for bounded comparison',
    size=[data.shape[1],data.shape[0]],outOfUnitDiscFraction=float(np.mean(x*x+y*y>1))),indent=2))
print('Decoded packed AG normals',data.shape[:2])
