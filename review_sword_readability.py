"""Compare bounded sword candidates without changing source, scene or renderer."""
from pathlib import Path
import argparse,itertools,json,math
import numpy as np
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output/sword-readability-review'
AUDIT=ROOT/'output/sword-readability-audit'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--profiles',nargs='+',default=['readable-v1','readable-v2'],
 choices=['readable-v1','readable-v2','readable-v3','readable-v4'],
 help='Completed candidate profiles to compare, in column order; baseline is always included.')
args=parser.parse_args()
assert len(args.profiles)==len(set(args.profiles)),'Duplicate profiles'
variants={'baseline':ROOT/'output/ranger-final-frames',**{name:OUT/name for name in args.profiles}}
manifests={k:json.loads((p/'frames.json').read_text()) for k,p in variants.items()}
records={k:{f['key']:f for f in m['frames']} for k,m in manifests.items()}
keys=list(records[args.profiles[0]])
assert all(set(keys)==set(records[name]) for name in args.profiles)
poses={p['key']:p for p in json.loads((AUDIT/'scene-measurements.json').read_text())['poses']}
mesh=json.loads((ROOT/'output/ranger-sword.json').read_text())
positions=np.array(mesh['positions']);indices=np.array(mesh['indices']).reshape(-1,3)[156:168]
bg=(49,69,44)
report={'frames':len(keys),'profiles':args.profiles,'variants':{},'perFrame':[],
 'measurementNote':'Blade ROI is projected blade triangles, restricted to the exposed middle25%-80% of centerline. Three manually reviewed unobstructed poses are aggregated. It is not a depth-tested material-ID pass.',
 'native64Factor':64/82,'wholeBodyDisplayNativeMagnification':2,
 'bladeDisplayRawMagnification':3,'bladeDisplayNativeMagnification':3*82/64}
for name,m in manifests.items():
 if name!='baseline':
  assert m['settings']['version']==6 and m['settings']['materialBinding']=='preserved-per-polygon',name
 report['variants'][name]={'settings':m['settings'],'finishSettings':m['finishSettings']}
for key in keys:
 original=records['baseline'][key]
 for name in variants:
  r=records[name][key]
  for field in ('seconds','sourceClip','direction','renderSize','orthographicScale','ground_pivot','pixels_per_unit'):
   assert r[field]==original[field],(name,key,field)
  for field in ('cameraElevation','pixelsPerWorld','pixelsPerUnit','lighting','samples','denoise','pixelFilter','colourTextureHash','outlineRadius'):
   assert manifests[name]['settings'][field]==manifests['baseline']['settings'][field],(name,field)
  assert manifests[name]['finishSettings']==manifests['baseline']['finishSettings']

# Single whole-body bounds across every pose and variant, preserving the same
# ground anchor and pixel/world ratio. All source canvases are384 square.
bounds=[]
for key in keys:
 for name,path in variants.items():
  im=Image.open(path/records[name][key]['image']).convert('RGBA');assert im.size==(384,384)
  bounds.append(im.getchannel('A').getbbox())
bounds=np.array(bounds);box=(int(bounds[:,0].min())-8,int(bounds[:,1].min())-8,int(bounds[:,2].max())+8,int(bounds[:,3].max())+8)
scale=128/82;whole_size=tuple(round((box[i+2]-box[i])*scale) for i in range(2))
cellw=max(310,whole_size[0]+12);cellh=whole_size[1]+54
columns=list(variants)
for batch in range(2):
 subkeys=keys[batch*4:batch*4+4]
 whole=Image.new('RGB',(cellw*len(variants),cellh*len(subkeys)),bg);wd=ImageDraw.Draw(whole)
 edge=Image.new('RGB',(310*len(variants),332*len(subkeys)),bg);ed=ImageDraw.Draw(edge)
 for row,key in enumerate(subkeys):
  pose=poses[key];p=np.array(list(pose['bladeProjectedVertices'].values()))
  projected=pose['bladeProjectedVertices'];base=np.mean([projected[str(i)] for i in [90,91,92,93]],axis=0);tip=np.array(projected['94'])
  center=(base+tip)/2;crop=(round(center[0])-48,round(center[1])-48,round(center[0])+48,round(center[1])+48)
  for col,(name,path) in enumerate(variants.items()):
   im=Image.open(path/records[name][key]['image']).convert('RGBA')
   part=im.crop(box).resize(whole_size,Image.Resampling.NEAREST)
   x=col*cellw;y=row*cellh;whole.paste(part,(x+6,y+42),part)
   wd.text((x+5,y+4),name,fill='white');wd.text((x+5,y+20),key,fill='white')
   part=im.crop(crop).resize((288,288),Image.Resampling.NEAREST)
   x=col*310;y=row*332;edge.paste(part,(x+10,y+40),part)
   ed.text((x+5,y+4),name,fill='white');ed.text((x+5,y+20),key,fill='white')
 whole.save(OUT/f'whole-body-comparison-{batch+1}.png')
 edge.save(OUT/f'blade-edge-comparison-{batch+1}.png')

view=np.array([[1,0,0],[0,-.5,-math.sqrt(3)/2]])
unobstructed={'melee_smooth_primary_d03_f00','melee_smooth_primary_d05_f08','melee_smooth_primary_d00_f08'}
for key in keys:
 pose=poses[key];matrix=np.array(pose['matrixWorld']);projected=pose['bladeProjectedVertices']
 base=np.mean([projected[str(i)] for i in [90,91,92,93]],axis=0);tip=np.array(projected['94']);axis=tip-base
 yy,xx=np.indices((384,384));t=((xx+.5-base[0])*axis[0]+(yy+.5-base[1])*axis[1])/np.dot(axis,axis)
 for name,path in variants.items():
  modified=positions.copy()
  if name!='baseline':
   modified[:,0]=-1.02580+(positions[:,0]+1.02580)*1.20
   modified[:,1]=.01763+(positions[:,1]-.01763)*1.45
  # Original projected coordinates plus exact projected local geometry deltas.
  projection={i:np.array(projected[str(i)])+view@matrix[:3,:3]@(modified[i]-positions[i])*(192/366) for i in {int(n) for tri in indices for n in tri}}
  mask=Image.new('L',(384,384));draw=ImageDraw.Draw(mask)
  for tri in indices:draw.polygon([tuple(projection[int(i)]) for i in tri],fill=255)
  geometric=(np.array(mask)>0)&(t>=.25)&(t<=.80)
  im=np.array(Image.open(path/records[name][key]['image']).convert('RGBA'))
  valid=geometric&(im[:,:,3]>=250);rgb=im[:,:,:3][valid].astype(float);luma=rgb@np.array([.2126,.7152,.0722])
  report['perFrame'].append({'key':key,'variant':name,'includedInAggregate':key in unobstructed,
   'geometryROIPixels':int(geometric.sum()),'opaqueROIPixels':len(rgb),
   'medianRGB':np.median(rgb,axis=0).tolist() if len(rgb) else None,
   'lumaPercentiles10_50_90':np.percentile(luma,[10,50,90]).tolist() if len(rgb) else None,
   'allRGB254Pixels':int(np.all(rgb>=254,axis=1).sum()),'anyChannel255Pixels':int(np.any(rgb==255,axis=1).sum())})
report['aggregate']={}
for name in variants:
 rows=[r for r in report['perFrame'] if r['variant']==name and r['includedInAggregate']]
 report['aggregate'][name]={'unobstructedPoseCount':len(rows),'opaqueROIPixels':sum(r['opaqueROIPixels'] for r in rows),
  'medianOfPoseMedianRGB':np.median([r['medianRGB'] for r in rows],axis=0).tolist(),
  'meanWithinPoseP90MinusP10':float(np.mean([r['lumaPercentiles10_50_90'][2]-r['lumaPercentiles10_50_90'][0] for r in rows])),
  'allRGB254Pixels':sum(r['allRGB254Pixels'] for r in rows),'anyChannel255Pixels':sum(r['anyChannel255Pixels'] for r in rows)}
report['candidatePixelDifferences']=[]
for first,second in itertools.combinations(args.profiles,2):
 for key in keys:
  a=np.array(Image.open(variants[first]/records[first][key]['image']))
  b=np.array(Image.open(variants[second]/records[second][key]['image']))
  report['candidatePixelDifferences'].append({'profiles':[first,second],'key':key,'changedPixels':int(np.any(a!=b,axis=2).sum()),
   'maxByteDelta':int(np.max(np.abs(a.astype(int)-b.astype(int))))})
report['candidatesAllIdentical']=bool(report['candidatePixelDifferences']) and all(r['changedPixels']==0 for r in report['candidatePixelDifferences'])
(OUT/'comparison-metrics.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report['aggregate'],indent=2))
if report['candidatesAllIdentical']:print('WARNING: Material candidates are identical; check per-polygon material assignments survive material-slot swaps.')
print('Wrote four comparison sheets and comparison-metrics.json; no source or installed file changed.')
