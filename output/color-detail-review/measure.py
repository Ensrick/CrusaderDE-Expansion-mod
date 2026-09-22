"""Read-only PNG comparison; writes numeric findings, never modifies artwork."""
from pathlib import Path
import json
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
rawdir = ROOT/'output/ranger-refined-raw-merged'
rawmanifest = json.loads((rawdir/'frames.json').read_text())
rawmap = {f['key']:f for f in rawmanifest['frames']}
finisheddir = ROOT/'output/ranger-refined-frames'
finishedmap = {f['key']:f for f in json.loads((finisheddir/'frames.json').read_text())['frames']}
keys = [f'walk_01_d{i:02d}_f00' for i in range(8)]
keys += [f'aim_native_d{i:02d}_f00' for i in [1,3,5,7]]
keys += [k for k in rawmap if 'melee' in k and '_d03_' in k and k.endswith(('f00','f03'))]
keys += [k for k in rawmap if 'rest' in k and '_d00_f00' in k]

def read(path):
    return np.asarray(Image.open(path).convert('RGBA'))

def describe(a,m):
    core = a[:,:,3] >= 250
    rgb = a[:,:,:3].astype(float)
    y = rgb @ np.array([.2126,.7152,.0722])
    mx,mn = rgb.max(2),rgb.min(2)
    sat = (mx-mn)/np.maximum(mx,1)
    team = core & (m[:,:,0]>=128)
    return {
        'opaquePixels': int(core.sum()),
        'lumaQuantiles': np.percentile(y[core],[10,25,50,75,90,99]).round(3).tolist(),
        'darkLumaUnder40Percent': float(100*(y[core]<40).mean()),
        'meanSaturation': float(sat[core].mean()),
        'allChannels254Percent': float(100*(mn[core]>=254).mean()),
        'teamMask128CoveragePercent': float(100*team.sum()/core.sum()),
        'teamLumaQuantiles': np.percentile(y[team],[10,50,90]).round(3).tolist() if team.any() else None,
        'teamMeanRGB': rgb[team].mean(0).round(3).tolist() if team.any() else None,
        'teamMaskMean': float(m[:,:,0][team].mean()) if team.any() else None,
    }

rows=[]
for key in keys:
    rawf,ff=rawmap[key],finishedmap[key]
    a,m = read(rawdir/rawf['image']),read(rawdir/rawf['mask'])
    b,n = read(finisheddir/ff['image']),read(finisheddir/ff['mask'])
    fully_opaque = a[:,:,3] == 255
    rows.append({'key':key,'raw':describe(a,m),'finished':describe(b,n),
                 'maxRgbDeltaAtRawAlpha255':int(np.abs(a[:,:,:3][fully_opaque].astype(int)-b[:,:,:3][fully_opaque]).max()),
                 'changedOpaquePixels':int(np.any(a[:,:,:3][fully_opaque] != b[:,:,:3][fully_opaque],axis=1).sum())})
native=[]
for index in range(8):
    name=f'body_archer-{index}'
    d=ROOT/'output/vanilla-style-reference'
    native.append({'key':name,'stats':describe(read(d/(name+'.png')),read(d/(name+'_m.png')))})
walk=rows[:8]
summary={}
for label,values in [('rawWalk',[r['raw'] for r in walk]),('finishedWalk',[r['finished'] for r in walk]),('nativeWalk',[r['stats'] for r in native])]:
    summary[label]={
        'medianAcrossFacingsBodyLuma':float(np.median([r['lumaQuantiles'][2] for r in values])),
        'medianDarkUnder40Percent':float(np.median([r['darkLumaUnder40Percent'] for r in values])),
        'medianSaturation':float(np.median([r['meanSaturation'] for r in values])),
        'medianTeamCoveragePercent':float(np.median([r['teamMask128CoveragePercent'] for r in values])),
        'medianTeamLuma':float(np.median([r['teamLumaQuantiles'][1] for r in values])),
    }
result={'method':'8 facing walk frames plus representative aim/melee/rest. Opaque alpha>=250. Rec709-weighted sRGB-byte luma, not linear light. Team mask red>=128. Native comparison is different artwork, not a target histogram.',
        'summary':summary,'rangerFrames':rows,'nativeFrames':native}
(OUT/'measurements.json').write_text(json.dumps(result,indent=2))
print(json.dumps(summary,indent=2))
print('raw-vs-finished: max fully opaque RGB delta=',max(r['maxRgbDeltaAtRawAlpha255'] for r in rows))
print('sampled frames=',len(rows))
