"""ART-14 check: limb cross-section DEPTH vs WIDTH, at rest and at full draw (Blender script).

Depth = back-to-belly, the bow-local X axis the limbs bend along (string and arrow lie in the X-Z
plane); width = bow-local Y, the broad face perpendicular to the draw plane. Each limb ring is
measured in its own frame (the bend rotation about Y undone), so a bend that shears or scales
the section would show as depth changing between rest and full draw.

  blender --background --factory-startup --threads 2 --python scripts/probe-bow-section.py
"""
import json, math, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ranger_bow_flex as f

CONFIGS = {'installed-0.8': dict(limb_length=1.30, limb_cross=1.22),
           'bowdraw-light-01': dict(limb_length=1.27, limb_cross=1.70, grip_cross=1.45, brace_factor=0.95,
                                    draw_gain=2.4, draw_axis_max_degrees=40, max_draw=60),
           'bowdraw-light-02': dict(limb_length=1.27, limb_cross=1.70, grip_cross=1.45, brace_factor=0.95,
                                    draw_gain=2.4, draw_axis_max_degrees=40, max_draw=60, depth_ratio=0.85)}
out = {}
for name, cfg in CONFIGS.items():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'output/ranger-sword-actions.blend'))
    r = f.install(bpy.context.scene, str(ROOT / 'output/ranger-bow.json'), log=lambda *a: None, **cfg)
    rig, arrow, bow = bpy.data.objects['RangerRig'], bpy.data.objects['RangerArrow'], bpy.data.objects['RangerBow']
    rows = {}
    for label, clip, t in (('rest', 'idle_01', 0.0), ('fullDraw', 'shoot_bow_end_01', 0.0)):
        rig.animation_data.action = bpy.data.actions['soldier.ranger.' + clip]
        arrow.hide_render = False
        bpy.context.scene.frame_set(1)
        angle = math.radians(r['runtime']['lastBendDegrees'])
        V = np.array([v.co[:] for v in bow.data.vertices])
        per = []
        for side, rings in enumerate(f.RINGS):
            sign = 1 if side == 0 else -1
            for j, ids in enumerate(rings):                # RINGS lists the grip ring first (z +-12), tip last
                P = V[ids] - V[ids].mean(0)
                undo = np.array(Matrix.Rotation(sign * angle * j / 4, 3, 'Y'))
                L = P @ undo.T
                per.append(dict(side=side, ring=j, depth=round(float(np.ptp(L[:, 0])), 3),
                                width=round(float(np.ptp(L[:, 1])), 3)))
        near = [x for x in per if x['ring'] == 1]
        rows[label] = dict(bendDegrees=round(math.degrees(angle), 2), rings=per,
                           ring1Depth=round(float(np.mean([x['depth'] for x in near])), 3),
                           ring1Width=round(float(np.mean([x['width'] for x in near])), 3))
        print(name, label, 'bend', rows[label]['bendDegrees'], 'ring1 depth', rows[label]['ring1Depth'],
              'width', rows[label]['ring1Width'], flush=True)
    out[name] = rows
(ROOT / 'output/lighting').mkdir(exist_ok=True, parents=True)
(ROOT / 'output/bow-section.json').write_text(json.dumps(out, indent=1))
print('wrote output/bow-section.json')
