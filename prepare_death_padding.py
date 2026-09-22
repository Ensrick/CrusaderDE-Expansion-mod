"""Resample only boundary-touching death frames on a larger transparent canvas."""
from pathlib import Path
import json
from PIL import Image
ROOT=Path(__file__).resolve().parent
directory=ROOT/'output/ranger-death-renders'
manifest=json.loads((directory/'frames.json').read_text())
tracks=[]
for direction in range(8):
    samples=[]
    for frame in manifest['frames']:
        if frame['direction'] != direction:continue
        with Image.open(directory/frame['image']) as image:
            bounds=image.getchannel('A').getbbox()
            if bounds and (bounds[0]==0 or bounds[1]==0 or bounds[2]==image.width or bounds[3]==image.height):
                samples.append({'sampleIndex':frame['sample'],'seconds':frame['seconds'],'arrow':False})
    if samples:
        tracks.append({'key':'death_native','sourceClip':'soldier.generic.death_arrow_1',
                       'directions':[direction],'samples':samples})
(ROOT/'output/ranger-death-padding-plan.json').write_text(json.dumps({'tracks':tracks},indent=2))
print('PADDING_RENDERS',sum(len(t['samples']) for t in tracks))
