"""Build a render plan that fixes the Ranger's idle twitch (ART-06).

Two separate defects, found in that order. The first is real and stays fixed; the second is the
one the author kept reporting after 0.5.0.

**1. The wrong number of slots.** From the live frame trace
(`BepInEx/plugins/RangerPrototype/Diagnostics/ranger-frames.csv`), the native front idle is
**15 frames, not 16**: `spriteAnimationFrame` runs 1..15 against `animationFrame` 689..703 and
index **688 is never displayed**. The original plan sampled 16 poses at `duration/16` and mapped
them to 688..703, so the shown span was only 0.375..5.625s of a 6.0s clip.

**2. Even time is the wrong ruler.** 0.5.0 corrected the count to 15 even 0.4s steps and the
author still reported the twitch. Measuring the clip with `scripts/measure-idle-motion.py` shows
why - `soldier.ranger.idle_01` is not evenly paced:

  * the arms cross over roughly the first 0.6s,
  * **hold crossed for about 4.7s**,
  * uncross over the last 0.6s,
  * and it closes exactly on its own start (loop-closure arc 0.000001 of a 19.6 total), so it is
    a true loop and needs no ping-pong.

Sampling that evenly in time spends eleven of the fifteen slots inside the frozen hold. Measured
motion per displayed frame under even time runs from **0.059 to 5.58 units - a 95x spread**: the
arms whip across in two displayed frames, sit dead still for eleven, then snap back in one.

So the slots are spaced evenly along the clip's **arc length in pose space** instead, blended
with 15% even time so the hold keeps a short beat rather than disappearing. That lands 6 frames
on the cross, 3 on the hold and 6 on the uncross - the return leg genuinely runs back through the
motion, which is what "it doesn't play in reverse when he crosses his arms" was describing - and
drops the spread to **2.4x**.

  blender --background --factory-startup --threads 2 --python scripts/measure-idle-motion.py
  py -3.13 scripts/build-idle-loop-plan.py

Writes output/idle-loop-plan.json, a drop-in --extra-plan that also carries the existing recovery
track so one file can drive a full render.
"""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECOVERY = ROOT / 'output/stab-recovery-review/recovery-visual-plan.json'
ANIMS = ROOT / 'output/ranger-animations.json'
MOTION = ROOT / 'output/idle-motion-samples.json'
MOTION_02 = ROOT / 'output/idle02-motion.json'
OUT = ROOT / 'output/idle-loop-plan.json'

DISPLAYED_SLOTS = 15     # native shows sprite frames 1..15 -> indices 689..703
FIRST_SHOWN_SAMPLE = 1   # f00 (index 688) is never displayed


def main():
    duration = json.loads(ANIMS.read_text())['clips']['soldier.ranger.idle_01']['duration']
    if not MOTION.exists():
        raise SystemExit(f'missing {MOTION}\nRun scripts/measure-idle-motion.py in Blender first; '
                         'the sample times come from the measured clip, not from a formula.')
    motion = json.loads(MOTION.read_text())
    if motion['slots'] != DISPLAYED_SLOTS:
        raise SystemExit(f'measured {motion["slots"]} slots, this plan needs {DISPLAYED_SLOTS}')
    if not motion['clipIsTrueLoop']:
        raise SystemExit('idle_01 no longer closes on its own start; an even sweep would snap - '
                         'the plan would need a ping-pong instead. Re-measure before rendering.')
    seconds = motion['seconds']
    assert len(seconds) == DISPLAYED_SLOTS and seconds == sorted(seconds), 'sample times must ascend'
    assert seconds[-1] < duration, 'the last sample must sit inside the clip'

    samples = [{'seconds': seconds[0], 'arrow': False, 'sampleIndex': 0}]
    for i, t in enumerate(seconds):
        samples.append({'seconds': t, 'arrow': False, 'sampleIndex': FIRST_SHOWN_SAMPLE + i})

    idle_track = {
        'key': 'idle_native', 'sourceClip': 'idle_01', 'directions': [0], 'samples': samples,
        'note': (f'{DISPLAYED_SLOTS} displayed slots spaced by motion, not by clock: even arc '
                 f'length in pose space blended with {motion["timeWeight"]:.0%} even time. '
                 f'Worst/best motion per displayed frame {motion["worstStepRatio"]}x, against '
                 f'{motion["worstStepRatioEvenTime"]}x for the even-time sampling 0.5.0 shipped. '
                 'Native sprite frames 1..15 sit on indices 689..703; 688 is never displayed, so '
                 'sample 0 duplicates sample 1 to keep the 16-entry shape.'),
        'motionPacing': {k: motion[k] for k in
                         ('timeWeight', 'totalArc', 'loopClosureArc', 'motionPerDisplayedStep',
                          'motionPerDisplayedStepEvenTime', 'worstStepRatio',
                          'worstStepRatioEvenTime')},
    }

    plan = json.loads(RECOVERY.read_text())
    tracks = [t for t in plan.get('tracks', []) if t.get('key') not in ('idle_native', 'rest_feedback')]
    tracks.append(idle_track)

    # ART-08. The second idle - the head-turn one the author reported - is the `rest_feedback`
    # track, sourceClip idle_02, on native indices 704-719. It never got the ART-06 treatment and
    # has the same defect for the same reason: measured 25.7x motion spread under even-time
    # sampling against 1.57x when paced by motion.
    #
    # ASSUMPTION, stated because it is not proven: idle_01's block has 16 entries of which the
    # first (688) is never displayed, established from a live frame trace. No such trace exists
    # for 704. This mirrors that structure - sample 0 duplicates sample 1 - because the blocks are
    # identical in shape and because the failure modes are asymmetric: if 704 IS displayed the
    # cost is one repeated frame at the loop point, whereas the opposite error would leave a gap.
    # If the head-turn idle shows a double-frame hitch in game, drop the duplicate.
    if MOTION_02.exists():
        second = json.loads(MOTION_02.read_text())
        if not second['clipIsTrueLoop']:
            raise SystemExit('idle_02 no longer closes on its own start; re-measure before rendering')
        seconds2 = second['seconds']
        assert seconds2 == sorted(seconds2), 'idle_02 sample times must ascend'
        samples2 = [{'seconds': seconds2[0], 'arrow': False, 'sampleIndex': 0}]
        for i, t in enumerate(seconds2):
            samples2.append({'seconds': t, 'arrow': False, 'sampleIndex': FIRST_SHOWN_SAMPLE + i})
        tracks.append({
            'key': 'rest_feedback', 'sourceClip': 'idle_02', 'directions': [0], 'samples': samples2,
            'note': (f'ART-08: {len(seconds2)} slots spaced by motion, not clock. Worst/best motion '
                     f'per displayed frame {second["worstStepRatio"]}x against '
                     f'{second["worstStepRatioEvenTime"]}x for even time. Native indices 704-719; '
                     'sample 0 duplicates sample 1, mirroring idle_native, which is an assumption '
                     'rather than trace evidence - see scripts/build-idle-loop-plan.py.'),
            'motionPacing': {k: second[k] for k in
                             ('timeWeight', 'totalArc', 'loopClosureArc', 'worstStepRatio',
                              'worstStepRatioEvenTime')},
        })
        print(f'idle_02 -> {len(seconds2)} motion-paced slots, spread {second["worstStepRatio"]}x '
              f'(even time was {second["worstStepRatioEvenTime"]}x)')
    else:
        print('WARNING: no idle02-motion.json; the head-turn idle keeps its even-time sampling')
    plan['tracks'] = tracks
    plan.setdefault('timingNotes', []).append(
        'ART-06: idle sampled by measured motion rather than by clock, so the cross and the '
        'uncross each get frames instead of eleven slots landing inside the still hold.')
    OUT.write_text(json.dumps(plan, indent=2), encoding='utf8')

    print(f'idle_01 {duration}s -> {DISPLAYED_SLOTS} motion-paced slots')
    print('displayed seconds:', seconds)
    print('motion per displayed frame:', motion['motionPerDisplayedStep'])
    print(f'spread {motion["worstStepRatio"]}x (even time was {motion["worstStepRatioEvenTime"]}x)')
    print('tracks in plan:', [t['key'] for t in tracks])
    print('wrote', OUT)


if __name__ == '__main__':
    main()
