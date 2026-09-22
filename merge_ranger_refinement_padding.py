"""Overlay larger-canvas rerenders without altering either original render manifest."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
out=ROOT/'output/ranger-refined-raw-merged';out.mkdir(exist_ok=True)
merged={}
for folder in ('ranger-refined-raw','ranger-refined-padding-raw'):
    manifest=json.loads((ROOT/'output'/folder/'frames.json').read_text())
    if not merged:result=dict(manifest)
    for f in manifest['frames']:
        item=dict(f)
        for field in ('image','mask','shadowGeometry'):item[field]='../'+folder+'/'+f[field]
        merged[f['key']]=item
result['frames']=list(merged.values())
result['paddingCorrection']='Three long alternate sword-swing silhouettes rerendered on384px transparent canvases, maintaining192/366 pixels/world and exact ground pivots.'
assert len(merged)==720
(out/'frames.json').write_text(json.dumps(result,indent=2))
print('MERGED_REFINED_PADDING',len(merged))
