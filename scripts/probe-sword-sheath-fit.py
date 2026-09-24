"""ART-16 check: does the sheathed blade stay inside the scabbard? (Blender script)

The scabbard (body component 10) is weighted 100% to the Pelvis and the sheathed sword is placed
in Pelvis-local space, so the fit is one rigid relationship; any poke-through is the same in
every non-melee frame and only its visibility changes with the facing. This measures it in the
scabbard TUBE's frame: mouth ring -> body ring (its two four-corner diamond sections), tapering to
the tip vertex. Each blade vertex is tested against the diamond interpolated at its depth
(|du|/hu + |dv|/hv <= 1), and the blade length left above the mouth is reported. Both the legacy
placement (SVD axis, guard 2 units proud) and the ART-16 seated placement are measured.

It applies the production readable-v3 blade widening (x1.20 thickness, x1.45 width about the
donor centreline) and the ART-02/07 sheath enlargement before measuring, like the bake does.

  blender --background --factory-startup --threads 2 --python scripts/probe-sword-sheath-fit.py -- \
      [--sheath-length 1.20 --sheath-cross 1.22 --align]
"""
import argparse, json, sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
p = argparse.ArgumentParser()
p.add_argument('--sheath-length', type=float, default=1.20)
p.add_argument('--sheath-cross', type=float, default=1.22)
p.add_argument('--out', type=Path, default=ROOT / 'output/sword-sheath-fit.json')
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'output/ranger-sword-actions.blend'))
import ranger_sheath, ranger_sword_sheath as ss
rig, body, sword = bpy.data.objects['RangerRig'], bpy.data.objects['Ranger'], bpy.data.objects['RangerSword']
ranger_sheath.install(str(ROOT / 'output/ranger-bow-preview/donor-inspection.json'),
                      length_factor=args.sheath_length, cross_factor=args.sheath_cross, log=lambda *a: None)
cx, cy = -1.02580, .01763
for i in ss.BLADE_VERTICES:
    v = sword.data.vertices[i]
    v.co.x = cx + (v.co.x - cx) * 1.20
    v.co.y = cy + (v.co.y - cy) * 1.45
sword.data.update()
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
mesh = ev.to_mesh()
S = np.array([list(body.matrix_world @ mesh.vertices[i].co) for i in ss.SCABBARD_VERTICES])
ev.to_mesh_clear()
mouth_ring, body_ring, tip, flat = ss.rings(S)
m0, m1 = mouth_ring.mean(0), body_ring.mean(0)
axis = (m1 - m0) / np.linalg.norm(m1 - m0)
u = flat - axis * (flat @ axis); u /= np.linalg.norm(u)
w = np.cross(axis, u)
L1, Lt = float((m1 - m0) @ axis), float((tip - m0) @ axis)


def section(ring):
    d = ring - ring.mean(0)
    du, dv = d @ u, d @ w
    c = ring.mean(0) + u * (du.max() + du.min()) / 2 + w * (dv.max() + dv.min()) / 2
    return c, (du.max() - du.min()) / 2, (dv.max() - dv.min()) / 2


(c0, hu0, hv0), (c1, hu1, hv1) = section(mouth_ring), section(body_ring)
res = {}
for mode in ('legacy', 'seated'):
    matrix, info = ss.measure(rig, body, sword, log=lambda *a: None, seat=(mode == 'seated'))
    ss.sheathe(rig, sword, matrix, info['bone'])
    bpy.context.view_layer.update()
    B = np.array([list(sword.matrix_world @ v.co) for i, v in enumerate(sword.data.vertices) if i in ss.BLADE_VERTICES])
    worst, outside = 0.0, 0
    for b in B:
        a = float((b - m0) @ axis)
        if a <= L1:
            t = min(max(a / L1, 0.0), 1.0)
            c, hu, hv = c0 + (c1 - c0) * t, hu0 + (hu1 - hu0) * t, hv0 + (hv1 - hv0) * t
        else:
            t = min((a - L1) / max(Lt - L1, 1e-6), 1.0)
            c, hu, hv = c1 + (tip - c1) * t, hu1 * (1 - t) + 1e-3, hv1 * (1 - t) + 1e-3
        d = b - c
        val = abs(d @ u) / hu + abs(d @ w) / hv
        worst = max(worst, val)
        outside += val > 1.0
    along = (B - m0) @ axis
    res[mode] = dict(exposedAboveMouth=round(float(max(0.0, -along.min())), 2),
                     worstDiamondRatio=round(float(worst), 3), bladeVerticesOutside=int(outside),
                     bladeCentreOffsetAtMouth=round(float(np.linalg.norm(
                         (B[np.argsort(along)[:6]].mean(0) - c0) - axis * ((B[np.argsort(along)[:6]].mean(0) - c0) @ axis))), 2),
                     pointToTip=round(float(Lt - along.max()), 2), standoff=info['guardStandoff'])
    print(mode, res[mode], flush=True)
res['tube'] = dict(mouthHalf=[round(hu0, 2), round(hv0, 2)], bodyHalf=[round(hu1, 2), round(hv1, 2)],
                   mouthToBodyRing=round(L1, 2), mouthToTip=round(Lt, 2))
print(json.dumps(res, indent=1))
args.out.write_text(json.dumps(res, indent=1), encoding='utf8')
