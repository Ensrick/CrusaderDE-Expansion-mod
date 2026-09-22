"""ART-06: choose the idle sample times by MOTION instead of by clock (Blender script).

Why this exists. 0.5.0 sampled the idle at 15 even 0.4s steps across the 6.0s clip and the author
still reports the idle "twitches back". Measuring the donor clip explains it - the clip is not
evenly paced at all:

    t(s)   0.000  0.375  0.750  1.125 ... 5.250  5.625  6.000
    pose-space distance from t=0
           0.00  15.74  22.53  22.86 ... 22.55   7.77   0.00

The arms cross over roughly the first 0.75s, **hold crossed for about 4.5s**, then uncross over
the last 0.75s, and the clip closes exactly on its own start (end-vs-start distance 0.000, so it
is a true loop and needs no ping-pong). Sampling that evenly in time spends eleven of fifteen
slots on one frozen crossed pose: the game then whips the arms across in two displayed frames,
sits still for eleven, and snaps back in one. That snap is the twitch.

The fix is to space the samples evenly along the clip's own **arc length in pose space**, so each
displayed frame advances the motion by the same visible amount and the cross and the uncross each
get the frames they need. A small time component is blended back in (`--time-weight`) so the hold
still reads as a brief pause rather than vanishing entirely - the arms cross, settle for a beat,
and come back out.

Run inside Blender; writes output/idle-motion-samples.json for scripts/build-idle-loop-plan.py.

  blender --background --factory-startup --threads 2 \
      --python scripts/measure-idle-motion.py -- [--clip soldier.ranger.idle_01] [--slots 15]
"""
import argparse, json, sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]

p = argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--scene', type=Path, default=ROOT / 'output/ranger-sword-actions.blend')
p.add_argument('--clip', default='soldier.ranger.idle_01')
p.add_argument('--slots', type=int, default=15, help='displayed native slots (689..703)')
p.add_argument('--time-weight', type=float, default=0.15,
               help='0 = purely motion-paced, 1 = the even-time sampling 0.5.0 shipped')
p.add_argument('--out', type=Path, default=ROOT / 'output/idle-motion-samples.json')
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

bpy.ops.wm.open_mainfile(filepath=str(args.scene))
scene = bpy.context.scene
rig = bpy.data.objects['RangerRig']
action = bpy.data.actions[args.clip]
rig.animation_data.action = action
fps = scene.render.fps
first, last = (int(round(x)) for x in action.frame_range)


def pose():
    bpy.context.view_layer.update()
    return [tuple(row)[:3] for b in rig.pose.bones for row in b.matrix]


def step(a, b):
    return sum((x - y) ** 2 for ra, rb in zip(a, b) for x, y in zip(ra, rb)) ** .5


# Arc length frame by frame across the whole clip, including the closing wrap back to the start.
scene.frame_set(first)
previous = pose()
start = previous
arc = [0.0]
for frame in range(first + 1, last + 1):
    scene.frame_set(frame)
    current = pose()
    arc.append(arc[-1] + step(previous, current))
    previous = current
closure = step(previous, start)
total = arc[-1]
span = last - first
seconds_at = [(frame - first) / fps for frame in range(first, last + 1)]

# Monotone progress curve: blend normalised arc length with normalised time.
w = args.time_weight
progress = [(1 - w) * (a / total) + w * (i / span) for i, a in enumerate(arc)]
assert all(b >= a for a, b in zip(progress, progress[1:])), 'progress curve must not go backwards'


def invert(target):
    """Seconds at which the blended progress curve first reaches `target`."""
    for i in range(1, len(progress)):
        if progress[i] >= target:
            lo, hi = progress[i - 1], progress[i]
            f = 0 if hi == lo else (target - lo) / (hi - lo)
            return seconds_at[i - 1] + f * (seconds_at[i] - seconds_at[i - 1])
    return seconds_at[-1]


samples = [round(invert(i / args.slots), 6) for i in range(args.slots)]
# What each displayed step is worth in motion, including the wrap - the number the stutter lives in.
def arc_between(t0, t1):
    def at(t):
        frame = t * fps
        i = min(int(frame), span)
        f = frame - i
        return arc[i] + f * (arc[min(i + 1, span)] - arc[i])
    return at(t1) - at(t0) if t1 >= t0 else (total - at(t0)) + at(t1) + closure


steps = [round(arc_between(samples[i], samples[(i + 1) % args.slots]), 4)
         for i in range(args.slots)]
even = [round(arc_between(i * 6.0 / args.slots, ((i + 1) % args.slots) * 6.0 / args.slots), 4)
        for i in range(args.slots)]

report = {
    'clip': args.clip, 'durationSeconds': span / fps, 'fps': fps, 'slots': args.slots,
    'timeWeight': w, 'totalArc': round(total, 4), 'loopClosureArc': round(closure, 6),
    'clipIsTrueLoop': closure < total * 0.01,
    'seconds': samples,
    'motionPerDisplayedStep': steps,
    'motionPerDisplayedStepEvenTime': even,
    'worstStepRatio': round(max(steps) / min(steps), 3) if min(steps) > 0 else None,
    'worstStepRatioEvenTime': round(max(even) / min(even), 3) if min(even) > 0 else None,
    'note': ('Samples are spaced evenly along the clip arc length in pose space, blended with '
             f'{w:.0%} even time so the crossed-arms hold keeps a short beat. The clip closes on '
             'its own start, so no ping-pong is needed - the wrap is just one more even step.'),
}
args.out.write_text(json.dumps(report, indent=2), encoding='utf8')
print(f'{args.clip}: {span} frames, {span / fps:.3f}s, totalArc={total:.3f}, '
      f'loopClosure={closure:.6f} (true loop: {report["clipIsTrueLoop"]})')
print('seconds:', samples)
print('motion per displayed step      :', steps)
print('motion per step, even time     :', even)
print(f'worst/best step ratio: {report["worstStepRatio"]} (even time was '
      f'{report["worstStepRatioEvenTime"]})')
print('wrote', args.out)
