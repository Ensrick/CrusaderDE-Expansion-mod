"""ART-14: spread the Ranger's bow draw across every pre-loose attack slot, paced by motion.

The author's verdict on the installed 0.8.x Ranger: "We still need more attack frames for drawing
the bow if possible with a bit more bend."

**The slot budget is fixed by the native Archer, and it is read, not assumed.**

  * Native tables (`output/native-archer/animation-table-evidence.json`, CrusaderDE.dll sha256
    fbcb9319...): draw 0x32D298 = 8 unique phases over 19 counters (4,3,2,2,2,2,2,2); normal aim
    0x32D478 = 1 phase; release 0x32D860 = 8 phases over 23 counters (1,2,3,4,5,1,1,6).
  * `ArcherUpdate` (output/native-archer/archer-update.txt): draw image = 0xF9 + phase*8 + dir
    (atlas 256-319), aim 0x139 + ... (320-327), release 0x179 + ... (384-447); draw ends in
    state 5 (aim), aim ends in state 6 (release), and the projectile is created at release
    phase 6 (`cmp [+0x6a0], 6` at 0x140C77).
  * Live frame traces agree (output/feedback-coverage/observed-ranger-frames.csv and
    output/headless-tests/20260922-133746-result-frames.csv): aiState 4 shows 256-319 with sprite
    frames 1-8, aiState 5 shows 320-327 frame 1, aiState 6 shows 384-447 frames 1-8.

So one shot has **17 slots per facing: 8 draw + 1 aim + 8 release**, and 35 native counters
(875 ms at 40 updates/s) pass before the arrow leaves. The runtime cannot show a 18th draw pose
without a private selector track like the melee one (a code change, out of scope here).

**Where the old sampling spent them.** Draw sampled `shoot_bow_01` evenly from 0.25 to 1.533 s.
Measured (`scripts/measure-draw-motion.py`), that clip is: arrow pulled from the back quiver
(0-0.65 s), brought down and laid across the bow (0.7-1.2 s), then the actual string pull from
~1.24 s (nock 15 units behind the string line) to 1.533 s (full draw, 51 units). Even time landed
only draw f06 (1.35 s) and f07 (1.533 s) in the pull - the string went from nocked to full in ONE
displayed step, the snap the author sees. Then aim and release phases 1-5 - six slots, 16
counters - all repeated the identical full-draw pose (`shoot_bow_end_01` at 0 s).

**New sampling.** Those six hold slots become draw frames. 14 distinct pre-loose poses instead
of 9, and 7 of them now lie in the pull instead of 2:

  * draw f00-f06 (17 counters): `shoot_bow_01` 0.25 s -> nock time, spaced by arc length in pose
    space blended with 15% time (the ART-06 ruler), placed at each slot's native start counter;
  * draw f07, aim, release f00-f03 (13 counters): the pull, spaced by **string draw distance**
    blended with 15% time, again at each slot's start counter, so the string advances at an even
    rate on screen instead of in one jump;
  * release f04 (5 counters, the last before the loose): `shoot_bow_end_01` at 0 s, the full-draw
    anchor the loose (release f05-f07, unchanged) continues from.

Writes output/draw-pacing-plan.json: output/idle-loop-plan.json (idle + recovery tracks) plus the
three re-timed shooting tracks, as a drop-in `--extra-plan`.

  py -3.13 scripts/build-draw-pacing-plan.py [--motion output/draw-motion-samples.json]
"""
from pathlib import Path
import argparse, json

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--motion', type=Path, default=ROOT / 'output/draw-motion-samples.json')
p.add_argument('--base-plan', type=Path, default=ROOT / 'output/idle-loop-plan.json')
p.add_argument('--out', type=Path, default=ROOT / 'output/draw-pacing-plan.json')
p.add_argument('--time-weight', type=float, default=0.15)
args = p.parse_args()

DRAW_COUNTERS = [4, 3, 2, 2, 2, 2, 2, 2]          # 0x32D298, phases 1..8
AIM_COUNTERS = [1]                                # 0x32D478
RELEASE_PRE_LOOSE = [1, 2, 3, 4, 5]               # 0x32D860 phases 1..5; phase 6 = projectile
PRE_SLOTS = 7                                     # draw f00-f06 before the nock
START_SECONDS = 0.25                              # the clip's first 0.25 s is the previous shot
OLD_DRAW_SECONDS = [0.25 + (1.533333420753479 - 0.25) * i / 7 for i in range(8)]


def main():
    m = json.loads(args.motion.read_text())
    s = m['samples']
    duration = m['durationSeconds']
    # Nock time: start of the final uninterrupted attached run (the pull itself).
    k = len(s) - 1
    assert s[k]['attached'], 'the clip must end at a nocked full draw'
    while k > 0 and s[k - 1]['attached']:
        k -= 1
    nock = s[k]['seconds']
    assert 1.0 < nock < duration - 0.1, f'unexpected nock time {nock}'

    def pace(lo, hi, metric):
        """Blended progress curve over [lo, hi]; returns an inverse: progress -> seconds."""
        seg = [r for r in s if lo - 1e-9 <= r['seconds'] <= hi + 1e-9]
        vals = [metric(r) for r in seg]
        # Monotone: a curve that dips (the nock settling) must not reorder the slots.
        for i in range(1, len(vals)):
            vals[i] = max(vals[i], vals[i - 1])
        span = vals[-1] - vals[0]
        w = args.time_weight
        prog = [(1 - w) * ((v - vals[0]) / span if span else 0) +
                w * (r['seconds'] - lo) / (hi - lo) for v, r in zip(vals, seg)]

        def inv(target):
            for i in range(1, len(prog)):
                if prog[i] >= target - 1e-12:
                    a, b = prog[i - 1], prog[i]
                    f = 0 if b == a else (target - a) / (b - a)
                    return seg[i - 1]['seconds'] + f * (seg[i]['seconds'] - seg[i - 1]['seconds'])
            return seg[-1]['seconds']
        return inv

    pre_counters = DRAW_COUNTERS[:PRE_SLOTS]
    pull_counters = DRAW_COUNTERS[PRE_SLOTS:] + AIM_COUNTERS + RELEASE_PRE_LOOSE
    starts = lambda cs: [sum(cs[:i]) for i in range(len(cs))]
    inv_pre = pace(START_SECONDS, nock, lambda r: r['arc'])
    pre = [round(inv_pre(c / sum(pre_counters)), 6) for c in starts(pre_counters)]
    inv_pull = pace(nock, duration, lambda r: r['draw'])
    pull_starts = starts(pull_counters)
    last = pull_starts[-1]
    pull = [round(inv_pull(c / last), 6) for c in pull_starts]
    pull[-1] = None  # the full-draw anchor comes from shoot_bow_end_01 at 0 s (identical pose)
    seconds = pre + pull
    assert all(b > a for a, b in zip(seconds[:-2], seconds[1:-1])), 'draw times must ascend'

    def at(t, key):
        return min(s, key=lambda r: abs(r['seconds'] - t))[key]

    draw_samples = [{'seconds': t, 'arrow': True} for t in seconds[:8]]
    aim_samples = [{'seconds': seconds[8], 'arrow': True, 'sourceClip': 'shoot_bow_01'}]
    release_samples = ([{'seconds': t, 'arrow': True, 'sourceClip': 'shoot_bow_01'} for t in seconds[9:13]] +
                       [{'seconds': 0.0, 'arrow': True},
                        {'seconds': 0.03, 'arrow': False}, {'seconds': 0.065, 'arrow': False},
                        {'seconds': 0.10000000149011612, 'arrow': False}])
    pulled = seconds[7:13] + [duration]
    evidence = {
        'slotBudgetPerFacing': {'draw': 8, 'aim': 1, 'release': 8, 'total': 17,
                                'preLooseCounters': sum(DRAW_COUNTERS) + 1 + sum(RELEASE_PRE_LOOSE),
                                'projectileAtReleasePhase': 6},
        'nockSeconds': nock, 'fullDrawSeconds': duration,
        'old': {'distinctPreLoosePoses': 9, 'posesInPull': sum(1 for t in OLD_DRAW_SECONDS if t >= nock),
                'drawSeconds': OLD_DRAW_SECONDS, 'identicalHoldSlots': 6},
        'new': {'distinctPreLoosePoses': 14, 'posesInPull': len(pulled),
                'drawSeconds': seconds[:13] + [duration],
                'stringDrawAtPullSlots': [round(at(t, 'draw'), 2) for t in pulled],
                'bendAtPullSlots': [round(at(t, 'bend'), 2) for t in pulled]},
        'bow': m['bow'],
    }
    plan = json.loads(args.base_plan.read_text())
    keep = [t for t in plan['tracks'] if t['key'] not in ('draw_native', 'aim_native', 'release_native')]
    note = ('ART-14: 14 distinct pre-loose poses across draw f00-f07, aim and release f00-f04; '
            'pre-nock paced by pose arc, the pull by string draw, both at native start counters. '
            'See scripts/build-draw-pacing-plan.py for the slot evidence.')
    keep += [
        {'key': 'draw_native', 'sourceClip': 'shoot_bow_01', 'samples': draw_samples, 'note': note},
        {'key': 'aim_native', 'sourceClip': 'shoot_bow_end_01', 'samples': aim_samples, 'note': note},
        {'key': 'release_native', 'sourceClip': 'shoot_bow_end_01', 'samples': release_samples, 'note': note},
    ]
    plan['tracks'] = keep
    plan['drawPacing'] = evidence
    plan.setdefault('timingNotes', []).append(
        'ART-14: aim and release phases 1-5 continue the pull instead of repeating the full-draw pose.')
    args.out.write_text(json.dumps(plan, indent=2), encoding='utf8')
    print(json.dumps(evidence, indent=1))
    print('wrote', args.out)


if __name__ == '__main__':
    main()
