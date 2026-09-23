"""Measure the pacing of any donor clip, and count gait cycles (Blender script).

Generalises `scripts/measure-idle-motion.py`, which solved ART-06 for `idle_01` only. Two jobs:

1. **Pacing.** Report the clip's arc length in pose space frame by frame, so a clip that spends most
   of its length motionless - as `idle_01` did, crossing the arms in 0.6s then holding 4.7s - is
   visible as a number instead of a complaint. Emits motion-paced sample times for any slot count.

2. **Gait cycles.** Track a foot bone through the clip and count how many times it completes a
   stride. This is the number behind `walkDonorCyclesPerNativeCycle`: if the donor clip contains
   two strides and the game plays it across one native gait cycle, the legs move at twice the rate
   the unit actually travels, which reads as the feet skating.

  blender --background --factory-startup --threads 2 --python scripts/measure-clip-motion.py -- \
      --clip soldier.ranger.idle_02 --slots 15 [--gait] [--out <path>]
"""
import argparse, json, sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]

p = argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--scene', type=Path, default=ROOT / 'output/ranger-sword-actions.blend')
p.add_argument('--clip', required=True)
p.add_argument('--slots', type=int, default=15)
p.add_argument('--time-weight', type=float, default=0.15)
p.add_argument('--gait', action='store_true', help='also count foot strides')
p.add_argument('--out', type=Path)
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

bpy.ops.wm.open_mainfile(filepath=str(args.scene))
scene = bpy.context.scene
rig = bpy.data.objects['RangerRig']
action = bpy.data.actions[args.clip]
rig.animation_data.action = action
fps = scene.render.fps
first, last = (int(round(x)) for x in action.frame_range)
span = last - first


def pose():
    bpy.context.view_layer.update()
    return [tuple(row)[:3] for b in rig.pose.bones for row in b.matrix]


def step(a, b):
    return sum((x - y) ** 2 for ra, rb in zip(a, b) for x, y in zip(ra, rb)) ** .5


scene.frame_set(first)
previous = start = pose()
arc = [0.0]
feet = {'Bip01 L Foot': [], 'Bip01 R Foot': []}
for name in feet:
    if name in rig.pose.bones:
        feet[name].append((rig.matrix_world @ rig.pose.bones[name].head).y)
for frame in range(first + 1, last + 1):
    scene.frame_set(frame)
    current = pose()
    arc.append(arc[-1] + step(previous, current))
    previous = current
    for name in feet:
        if name in rig.pose.bones:
            feet[name].append((rig.matrix_world @ rig.pose.bones[name].head).y)
closure = step(previous, start)
total = arc[-1]
seconds_at = [(f - first) / fps for f in range(first, last + 1)]

w = args.time_weight
progress = [(1 - w) * (a / total) + w * (i / span) for i, a in enumerate(arc)]


def invert(target):
    for i in range(1, len(progress)):
        if progress[i] >= target:
            lo, hi = progress[i - 1], progress[i]
            f = 0 if hi == lo else (target - lo) / (hi - lo)
            return seconds_at[i - 1] + f * (seconds_at[i] - seconds_at[i - 1])
    return seconds_at[-1]


samples = [round(invert(i / args.slots), 6) for i in range(args.slots)]

print(f'{args.clip}: {span} frames, {span / fps:.3f}s, totalArc={total:.3f}, '
      f'loopClosure={closure:.6f} (true loop: {closure < total * 0.01})')
# Where does the motion actually sit? Quartiles of arc length against time.
for q in (0.25, 0.5, 0.75):
    t = invert(q) if w == 0 else next(seconds_at[i] for i, a in enumerate(arc) if a >= total * q)
    print(f'  {q:.0%} of the motion is done by t={t:.3f}s ({t / (span / fps):.0%} of the clip)')
print('motion-paced seconds:', samples)
even = [round(i * (span / fps) / args.slots, 4) for i in range(args.slots)]


def gaps(times):
    def arc_at(t):
        frame = t * fps
        i = min(int(frame), span)
        f = frame - i
        return arc[i] + f * (arc[min(i + 1, span)] - arc[i])
    out = []
    for i in range(len(times)):
        a, b = times[i], times[(i + 1) % len(times)]
        out.append(round((arc_at(b) - arc_at(a)) if b >= a else (total - arc_at(a)) + arc_at(b) + closure, 4))
    return out


paced, flat = gaps(samples), gaps(even)
print(f'motion per displayed frame  paced: {min(paced):.3f}..{max(paced):.3f} '
      f'(spread {max(paced) / max(min(paced), 1e-9):.2f}x)')
print(f'                        even time: {min(flat):.3f}..{max(flat):.3f} '
      f'(spread {max(flat) / max(min(flat), 1e-9):.2f}x)')

report = dict(clip=args.clip, durationSeconds=span / fps, fps=fps, slots=args.slots,
              timeWeight=w, totalArc=round(total, 4), loopClosureArc=round(closure, 6),
              clipIsTrueLoop=closure < total * 0.01, seconds=samples,
              motionPerDisplayedStep=paced, motionPerDisplayedStepEvenTime=flat,
              worstStepRatio=round(max(paced) / max(min(paced), 1e-9), 3),
              worstStepRatioEvenTime=round(max(flat) / max(min(flat), 1e-9), 3))

if args.gait:
    # A stride is one full oscillation of a foot along the travel axis. Count sign changes of the
    # forward velocity and halve: two turning points per cycle.
    for name, series in feet.items():
        if len(series) < 3:
            continue
        deltas = [b - a for a, b in zip(series, series[1:])]
        turns = sum(1 for a, b in zip(deltas, deltas[1:]) if a > 0 >= b or a < 0 <= b)
        cycles = turns / 2
        print(f'  {name}: {turns} turning points -> {cycles:.1f} stride cycle(s) in {span / fps:.3f}s')
        report.setdefault('gait', {})[name] = dict(turningPoints=turns, strideCycles=cycles)

if args.out:
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding='utf8')
    print('wrote', args.out)
