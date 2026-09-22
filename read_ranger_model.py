"""Use the unmodified io_scene_zhufile Vision readers for validated mesh sections.

Reference implementation: https://github.com/iankona/io_scene_zhufile
Materials in Crusader 2 differ; use the game's material XML instead of that parser.
"""
from pathlib import Path
import json
import sys
import numpy as np

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'vendor/zhufile-release/io_scene_烛龙数据/文件'))
from bpformat import bpnumpy
from projectanarchy.anarchyfile import anarchyfile
from projectanarchy.anarchymodel import modelclasses

path = root / (sys.argv[1] if len(sys.argv) > 1 else 'source-assets/meshes/characters/ranger/ranger.high.model')
destination = root / (sys.argv[2] if len(sys.argv) > 2 else 'output/ranger-model.json')
bp = bpnumpy.类().filepath(str(path))
try:
    model = anarchyfile(bp, {k: v for k, v in modelclasses.items() if k in ('HSMV', 'LEKS', 'THGW', 'MBUS')})
    mesh = model.HSMV.mesh
    result = {'positions': mesh.顶点列表, 'uv': mesh.顶点UV列表,
              'indices': mesh.顶点Loop列表,
              'bones': model.LEKS.骨骼节点列表 if hasattr(model, 'LEKS') else [],
              'weights': model.THGW.顶点骨骼组列表 if hasattr(model, 'THGW') else [[] for _ in mesh.顶点列表]}
    count = len(result['positions'])
    assert count == len(result['uv']) == len(result['weights'])
    assert len(result['indices']) % 3 == 0
    assert all(0 <= i < count for i in result['indices'])
    assert np.isfinite(result['positions']).all()
    sums = [sum(float(w) for _, w in group) for group in result['weights']]
    assert not result['bones'] or max(abs(x - 1) for x in sums) < 0.01
    assert all(0 <= int(i) < len(result['bones']) for group in result['weights'] for i, _ in group)
    def scalar(value):
        if isinstance(value, np.generic): return value.item()
        raise TypeError(type(value).__name__)
    destination.write_text(json.dumps(result, default=scalar), encoding='utf-8')
    print(json.dumps({'vertices': count, 'triangles': len(result['indices']) // 3,
                      'bones': len(result['bones']), 'weight_sum_range': [min(sums),max(sums)],
                      'bounds': [np.min(result['positions'],axis=0).tolist(), np.max(result['positions'],axis=0).tolist()]}))
finally:
    bp.close()
