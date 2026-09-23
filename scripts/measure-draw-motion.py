"""ART-14: measure the bow draw so the attack slots can be paced by motion (Blender script).

The author's verdict on the installed Ranger: "the bow is a bit thin and lacking visibility ... We
still need more attack frames for drawing the bow if possible with a bit more bend." Revised the
same day: keep the length ("actually pretty long"), a little less bowed at rest, a deeper bend at
full draw, thicker and brighter.

This script is the measuring half. It steps the real `soldier.ranger.shoot_bow_01` clip through
the real bow-flex handler at 120 Hz and records, per sample:

  * the rig pose (every bone's 3x3), so the clip's arc length in pose space can pace the slots
    the way `scripts/measure-idle-motion.py` paced the idle for ART-06;
  * the nock's distance behind the braced string line, i.e. how far the string is pulled;
  * the solved limb bend and whether the nock is attached.

It also measures the two poses the draw has to join up with: `shoot_bow_end_01` at 0s (the pose
the native release shows until the projectile phase) and `volley_pullback_01` at 1.1s (the first
volley-aim pose, which follows the same shared draw block).

`--sweep` instead reports bow geometry - unstrung/strung span, brace angle and the bend at the
clip's deepest draw - for a grid of limb length and brace factor, so the shape can be chosen
against numbers rather than by eye.

  blender --background --factory-startup --threads 2 --python scripts/measure-draw-motion.py -- \
      --limb-length 1.27 --limb-cross 1.70 --grip-cross 1.45 --brace-factor 0.95       --draw-gain 2.4 --draw-axis-max 40 --max-draw 60
  blender --background --factory-startup --threads 2 --python scripts/measure-draw-motion.py -- --sweep

Writes output/draw-motion-samples.json (or output/draw-geometry-sweep.json) for
scripts/build-draw-pacing-plan.py.
"""
import argparse, importlib, json, math, sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--scene', type=Path, default=ROOT / 'output/ranger-sword-actions.blend')
p.add_argument('--bow-json', type=Path, default=ROOT / 'output/ranger-bow.json')
p.add_argument('--limb-length', type=float, default=1.30)
p.add_argument('--limb-cross', type=float, default=1.22)
p.add_argument('--grip-cross', type=float, default=1.0)
p.add_argument('--brace-factor', type=float, default=None)
p.add_argument('--draw-gain', type=float, default=1.0)
p.add_argument('--draw-axis-max', type=float, default=None)
p.add_argument('--max-draw', type=float, default=None)
p.add_argument('--wood-gain', type=float, default=1.0)
p.add_argument('--hz', type=int, default=120)
p.add_argument('--sweep', action='store_true')
p.add_argument('--out', type=Path)
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

DRAW_CLIP = 'soldier.ranger.shoot_bow_01'


def load(limb_length, limb_cross, grip_cross, brace_factor, draw_gain=None, axis=None):
    bpy.ops.wm.open_mainfile(filepath=str(args.scene))
    import ranger_bow_flex
    importlib.reload(ranger_bow_flex)
    report = ranger_bow_flex.install(bpy.context.scene, str(args.bow_json), limb_length=limb_length,
                                     limb_cross=limb_cross, grip_cross=grip_cross,
                                     brace_factor=brace_factor, log=lambda *a: None,
                                     draw_gain=args.draw_gain if draw_gain is None else draw_gain,
                                     draw_axis_max_degrees=args.draw_axis_max if axis is None else axis,
                                     max_draw=args.max_draw, wood_gain=args.wood_gain)
    return bpy.context.scene, bpy.data.objects['RangerRig'], bpy.data.objects.get('RangerArrow'), report


def set_pose(scene, rig, arrow, clip, seconds, arrow_visible=True):
    # Exactly the renderer's frame convention (render_ranger_refinement.py).
    rig.animation_data.action = bpy.data.actions[clip]
    rig.rotation_euler.z = 0
    if arrow:
        arrow.hide_render = not arrow_visible
    frame = 1 + 30 * seconds
    scene.frame_set(int(frame), subframe=frame - int(frame))


def pose(rig):
    return np.array([[tuple(row)[:3] for row in b.matrix] for b in rig.pose.bones]).ravel()


def sample(scene, rig, arrow, report, clip, seconds, arrow_visible=True):
    set_pose(scene, rig, arrow, clip, seconds, arrow_visible)
    rt = report['runtime']
    return dict(seconds=round(seconds, 6), bend=rt['lastBendDegrees'], attached=rt['lastAttached'],
                draw=rt.get('lastDrawDistance', 0.0), axis=rt.get('lastDrawAxisDegrees')), pose(rig)


if args.sweep:
    rows = []
    for limb in (1.30, 1.38, 1.42, 1.46):
        for brace in (0.93, 0.90, 0.88, 0.86, 0.84):
            try:
                scene, rig, arrow, report = load(limb, args.limb_cross, args.grip_cross, brace)
            except AssertionError as exc:
                rows.append(dict(limb=limb, brace=brace, error=str(exc)))
                continue
            duration = bpy.data.actions[DRAW_CLIP].frame_range[1] / 30
            bends = []
            for i in range(0, 61):
                t = 0.9 + (duration - 0.9) * i / 60
                s, _ = sample(scene, rig, arrow, report, DRAW_CLIP, t)
                bends.append((s['bend'], s['attached']))
            end, _ = sample(scene, rig, arrow, report, 'soldier.ranger.shoot_bow_end_01', 0.0)
            row = dict(limb=limb, brace=brace, unstrung=round(report['unstrungTipSpan'], 2),
                       strung=round(report['strungTipSpan'], 2),
                       braceAngle=round(report['braceAngleDegrees'], 2),
                       peakDrawBend=round(max(b for b, a in bends if a), 2) if any(a for _, a in bends) else None,
                       fullDrawBend=round(end['bend'], 2), fullDrawAttached=end['attached'])
            rows.append(row)
            print(row, flush=True)
    out = args.out or ROOT / 'output/draw-geometry-sweep.json'
    out.write_text(json.dumps(rows, indent=2), encoding='utf8')
    print('wrote', out)
    raise SystemExit(0)

scene, rig, arrow, report = load(args.limb_length, args.limb_cross, args.grip_cross, args.brace_factor)
action = bpy.data.actions[DRAW_CLIP]
duration = (action.frame_range[1] - action.frame_range[0]) / 30
n = int(round(duration * args.hz))
records, poses = [], []
for i in range(n + 1):
    s, v = sample(scene, rig, arrow, report, DRAW_CLIP, duration * i / n)
    records.append(s)
    poses.append(v)
arc = [0.0]
for a, b in zip(poses, poses[1:]):
    arc.append(arc[-1] + float(np.linalg.norm(b - a)))
for r, a in zip(records, arc):
    r['arc'] = round(a, 5)
end, end_pose = sample(scene, rig, arrow, report, 'soldier.ranger.shoot_bow_end_01', 0.0)
volley, volley_pose = sample(scene, rig, arrow, report, 'soldier.ranger.volley_pullback_01', 1.1)


def join(t, other):
    """Pose-space jump from the draw clip at t to another clip's pose."""
    i = min(range(len(records)), key=lambda k: abs(records[k]['seconds'] - t))
    return round(float(np.linalg.norm(poses[i] - other)), 4)


result = dict(
    clip=DRAW_CLIP, durationSeconds=duration, hz=args.hz, totalArc=round(arc[-1], 4),
    bow={k: report[k] for k in ('limbLengthFactor', 'limbCrossSectionFactor', 'gripCrossSectionFactor',
                                'braceFactor', 'braceAngleDegrees', 'unstrungTipSpan', 'strungTipSpan',
                                'restStringLength', 'maxBendDegrees', 'drawGain', 'drawAxisMaxDegrees', 'maxDraw')},
    fullDrawPose=dict(clip='soldier.ranger.shoot_bow_end_01', seconds=0.0, bend=end['bend'],
                      attached=end['attached'], draw=end['draw'],
                      jumpFromDrawEnd=join(duration, end_pose)),
    volleyAimPose=dict(clip='soldier.ranger.volley_pullback_01', seconds=1.1, bend=volley['bend'],
                       attached=volley['attached'], draw=volley['draw']),
    volleyJoinFrom={f'{t:.3f}': join(t, volley_pose) for t in (0.8, 1.0, 1.2, 1.35, 1.45, duration)},
    samples=records)
out = args.out or ROOT / 'output/draw-motion-samples.json'
out.write_text(json.dumps(result, indent=1), encoding='utf8')
print(json.dumps({k: v for k, v in result.items() if k != 'samples'}, indent=1))
for r in records[::6]:
    print(f"{r['seconds']:6.3f} arc={r['arc']:8.3f} draw={r['draw']:7.2f} axis={r['axis'] or 0:6.1f} bend={r['bend']:6.2f} att={r['attached']}")
print('wrote', out)
