"""Offline, deterministic Men-at-Arms neutral art/team-mask REVIEW candidate.

Requires only the installed donor's audited local model/UV and original 1024px
diffuse. Does not invoke Blender or the game. Refuses to overwrite output.
"""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[2]
GUIDE=ROOT/'output/shc2-men-at-arms/uv-guide-v1'
SRC=ROOT/'output/shc2-men-at-arms/2d-sources-v1/man_of_arms-unaltered-decode.png'
OUT=ROOT/'output/shc2-men-at-arms/2d-candidates/maa-team-source-v1'
EXPECTED_MODEL='fd522ab23ad7a1860f58bee48b530888adb9fec6e1fe796246e0d61e1556f327'
EXPECTED_DIFFUSE='52962effb346cb31636ad28d50171be6f3f90560b203762352a39f878724b4da'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def loadmask(name):return np.asarray(Image.open(GUIDE/(name+'-uvmask.png')).convert('L'))>0

if sha(GUIDE/'man_of_arms.high.model')!=EXPECTED_MODEL:raise ValueError('Model donor changed')
if sha(SRC)!=EXPECTED_DIFFUSE:raise ValueError('Diffuse donor changed')
if OUT.exists():raise FileExistsError(OUT)
model=json.loads((GUIDE/'man_of_arms-model.json').read_text())
vertices=np.asarray(model['positions'],dtype=np.float64)
uv=np.asarray(model['uv'],dtype=np.float64)
triangles=np.asarray(model['indices'],dtype=np.int32).reshape(-1,3)
source=np.asarray(Image.open(SRC).convert('RGBA'),dtype=np.uint8)
if len(triangles)!=1693 or source.shape!=(1024,1024,4):raise ValueError('Unexpected donor geometry/texture')

# Project a physical cross on the front tunic through each actual UV triangle.
# The bars are in the model's bind-pose x/z coordinates; this avoids guessing
# a cross in the atlas's rotated tunic island. 2x supersampling softens edges.
HI=2
cross_hi=np.zeros((1024*HI,1024*HI),dtype=np.uint8)
front_faces=[]
for faceid in range(928,1108):
    ids=triangles[faceid]; pos=vertices[ids]
    normal=np.cross(pos[1]-pos[0],pos[2]-pos[0]);normal/=np.linalg.norm(normal)
    if normal[1]<-0.25:front_faces.append(faceid)
for faceid in front_faces:
    ids=triangles[faceid]; pos=vertices[ids]; points=uv[ids]*1024*HI
    xmin=max(0,int(np.floor(points[:,0].min())));xmax=min(1024*HI-1,int(np.ceil(points[:,0].max())))
    ymin=max(0,int(np.floor(points[:,1].min())));ymax=min(1024*HI-1,int(np.ceil(points[:,1].max())))
    if xmax<xmin or ymax<ymin:continue
    yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
    a,b,c=points;ab=b-a;ac=c-a;det=ab[0]*ac[1]-ab[1]*ac[0]
    if abs(det)<1e-7:continue
    dx=xx+.5-a[0];dy=yy+.5-a[1]
    w1=(dx*ac[1]-dy*ac[0])/det;w2=(ab[0]*dy-ab[1]*dx)/det;w0=1-w1-w2
    inside=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)
    wx=w0*pos[0,0]+w1*pos[1,0]+w2*pos[2,0]
    wz=w0*pos[0,2]+w1*pos[1,2]+w2*pos[2,2]
    vertical=(abs(wx)<=3.5)&(wz>=140)&(wz<=170)
    horizontal=(abs(wx)<=16)&(wz>=153)&(wz<=160)
    region=cross_hi[ymin:ymax+1,xmin:xmax+1]
    region[inside&(vertical|horizontal)]=255
cross=np.asarray(Image.fromarray(cross_hi,'L').resize((1024,1024),Image.Resampling.BOX),dtype=np.uint8).copy()
cross[~loadmask('tunic_front')]=0
cross[loadmask('tunic_back')]=0

# The original chest laces are very dark and stay neutral/visible as a raised
# garment detail; they interrupt rather than become bright red/blue thread.
original_rgb=source[:,:,:3].astype(np.float32)
luma=original_rgb@np.array([0.2126,0.7152,0.0722],dtype=np.float32)
cross[luma<74]=0

result=source.copy()
team=cross.copy()
cloth_masks={
  'sleeve_x_positive':loadmask('sleeve_x_positive'),
  'sleeve_x_negative':loadmask('sleeve_x_negative'),
  'trouser_x_positive':loadmask('trouser_x_positive'),
  'trouser_x_negative':loadmask('trouser_x_negative'),
}
for name,selection in cloth_masks.items():
    # Source chainmail and trousers are very dark; lift their actual luminance
    # into a neutral midtone while preserving their woven/worn detail. The
    # DE red channel can then apply any owner hue without the donor's brown cast.
    value=np.clip(luma*1.28+36,36,178)
    for channel,offset in enumerate((2,1,-2)):
        result[:,:,channel][selection]=np.rint(np.clip(value[selection]+offset,0,255)).astype(np.uint8)
    team[selection]=255

assert np.array_equal(result[:,:,3],source[:,:,3])
for untouched in ('boots','gloves_and_vambraces','helmet_cap','tunic','face_skin','waist_sheath','neck_coif'):
    sel=loadmask(untouched)
    if not np.array_equal(result[sel],source[sel]):raise AssertionError(f'Unexpected diffuse edit: {untouched}')
for untouched in ('boots','gloves_and_vambraces','helmet_cap','tunic_back','face_skin','waist_sheath','neck_coif'):
    if np.any(team[loadmask(untouched)]):raise AssertionError(f'Unexpected team selection: {untouched}')

OUT.mkdir(parents=True,exist_ok=False)
neutral=OUT/'maa-neutral-diffuse.png';team_path=OUT/'maa-team-uvmask.png'
Image.fromarray(result,'RGBA').save(neutral)
Image.fromarray(team,'L').save(team_path)

def simulate(palette):
    amount=team.astype(np.float32)[:,:,None]/255
    shade=np.asarray(palette,dtype=np.float32)[None,None,:]
    return np.rint(result[:,:,:3].astype(np.float32)*((1-amount)+amount*shade)).clip(0,255).astype(np.uint8)
red=simulate((0.95,0.12,0.12));blue=simulate((0.20,0.45,0.95))
Image.fromarray(red,'RGB').save(OUT/'maa-red-uv-preview.png')
Image.fromarray(blue,'RGB').save(OUT/'maa-blue-uv-preview.png')

def render_front_back(texture,back=False):
    height=700;width=600;scale=2.9;cx=300;ground=665
    canvas=np.zeros((height,width,3),dtype=np.uint8);canvas[:]=(38,40,43)
    depthbuf=np.full((height,width),np.inf)
    for face in triangles:
        pos=vertices[face]
        screen=np.stack((cx+pos[:,0]*scale,ground-pos[:,2]*scale),axis=1)
        xmin=max(0,int(np.floor(screen[:,0].min())));xmax=min(width-1,int(np.ceil(screen[:,0].max())))
        ymin=max(0,int(np.floor(screen[:,1].min())));ymax=min(height-1,int(np.ceil(screen[:,1].max())))
        if xmin>xmax or ymin>ymax:continue
        yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
        a,b,c=screen;ab=b-a;ac=c-a;det=ab[0]*ac[1]-ab[1]*ac[0]
        if abs(det)<1e-7:continue
        dx=xx+.5-a[0];dy=yy+.5-a[1]
        w1=(dx*ac[1]-dy*ac[0])/det;w2=(ab[0]*dy-ab[1]*dx)/det;w0=1-w1-w2
        inside=(w0>=-1e-5)&(w1>=-1e-5)&(w2>=-1e-5)
        y=w0*pos[0,1]+w1*pos[1,1]+w2*pos[2,1]
        depth=-y if back else y
        old=depthbuf[ymin:ymax+1,xmin:xmax+1]
        select=inside&(depth<old)
        if not select.any():continue
        uvs=w0[...,None]*uv[face[0]]+w1[...,None]*uv[face[1]]+w2[...,None]*uv[face[2]]
        tx=np.clip((uvs[...,0]*1024).astype(np.int32),0,1023)
        ty=np.clip((uvs[...,1]*1024).astype(np.int32),0,1023)
        region=canvas[ymin:ymax+1,xmin:xmax+1]
        region[select]=texture[ty[select],tx[select],:3]
        old[select]=depth[select]
    return Image.fromarray(canvas,'RGB')

panels={
 'Source front':render_front_back(source),
 'Red team front':render_front_back(red),
 'Blue team front':render_front_back(blue),
 'Red team back':render_front_back(red,back=True),
}
for label,pic in panels.items():pic.save(OUT/(label.lower().replace(' ','-')+'.png'))
font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',22)
sheet=Image.new('RGB',(4*600,755),(29,31,34));d=ImageDraw.Draw(sheet)
for i,(label,pic) in enumerate(panels.items()):
    sheet.paste(pic,(i*600,43));d.text((i*600+12,8),label+' — UV projection',font=font,fill='white')
sheet.save(OUT/'maa-team-review-contact.png')

cross_pixels=int(np.count_nonzero(cross))
manifest={'schema':'sc2-maa-team-source-review-v1','status':'review-only source-art and team-mask candidate; unlit bind-pose projections, not game render',
 'sourceDiffuse':str(SRC),'sourceDiffuseSha256':sha(SRC),
 'modelSha256':sha(GUIDE/'man_of_arms.high.model'),
 'neutralDiffuse':neutral.name,'neutralDiffuseSha256':sha(neutral),
 'teamMask':team_path.name,'teamMaskSha256':sha(team_path),
 'contact':str(OUT/'maa-team-review-contact.png'),'contactSha256':sha(OUT/'maa-team-review-contact.png'),
 'alphaPreserved':True,'crossSelectedPixels':cross_pixels,
 'sleeveSelectedPixels':int(sum(np.count_nonzero(cloth_masks[n]) for n in cloth_masks if n.startswith('sleeve'))),
 'trouserSelectedPixels':int(sum(np.count_nonzero(cloth_masks[n]) for n in cloth_masks if n.startswith('trouser'))),
 'unalteredDiffuseGroups':['boots','gloves_and_vambraces','helmet_cap','tunic','face_skin','waist_sheath','neck_coif'],
 'teamMaskAbsentFrom':['boots','gloves_and_vambraces','helmet_cap','tunic_back','face_skin','waist_sheath','neck_coif'],
 'cross':'front-only geometric x±3.5/z140..170 vertical and x±16/z153..160 horizontal, low-luminance laces excluded',
 'limitations':['Unlit unposed projection only; inspect normal-map/lighting and animations in hidden render before production.',
                'Dark chest laces visibly interrupt cross vertical bar; a later texture revision may inpaint them.',
                'Actual game palette response must be checked; red/blue are illustrative multiplicative previews.']}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
