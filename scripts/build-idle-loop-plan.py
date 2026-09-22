"""Build a render plan that fixes the Ranger's idle stutter (ART-06).

Evidence, from the live frame trace captured in real sessions
(`BepInEx/plugins/RangerPrototype/Diagnostics/ranger-frames.csv`): the native front idle is
**15 frames, not 16**. `spriteAnimationFrame` runs 1..15 against `animationFrame` 689..703, and
index **688 is never displayed**. The loop ascends 689 -> 703 and wraps straight back.

The current plan (`prepare_native_expansion.py`) samples 16 poses at `duration/16` = 0.375s and
maps them to 688..703. Because 688 never plays, the shown span is only 0.375..5.625s of a 6.0s
clip, so the wrap from 703 back to 689 jumps a 0.375s gap - the stutter - and the motion inside
that gap, which includes the arms uncrossing, is never seen.

Fix: sample the **15 displayed slots evenly across the whole clip** at `duration/15` = 0.4s, so
689..703 carry 0.0, 0.4 ... 5.6 and the wrap is exactly one more 0.4s step. Slot 688 keeps a
duplicate of the first pose: it is never shown, and keeping it preserves the 16-entry shape the
mapping and the atlas validators expect.

  py -3.13 scripts/build-idle-loop-plan.py

Writes output/idle-loop-plan.json, a drop-in --extra-plan that also carries the existing
recovery track so one file can drive a full render.
"""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECOVERY = ROOT / 'output/stab-recovery-review/recovery-visual-plan.json'
ANIMS = ROOT / 'output/ranger-animations.json'
OUT = ROOT / 'output/idle-loop-plan.json'

DISPLAYED_SLOTS = 15     # native shows sprite frames 1..15 -> indices 689..703
FIRST_SHOWN_SAMPLE = 1   # f00 (index 688) is never displayed


def main():
    duration = json.loads(ANIMS.read_text())['clips']['soldier.ranger.idle_01']['duration']
    step = duration / DISPLAYED_SLOTS

    samples = [{'seconds': 0.0, 'arrow': False, 'sampleIndex': 0}]
    for i in range(DISPLAYED_SLOTS):
        samples.append({'seconds': round(i * step, 6), 'arrow': False,
                        'sampleIndex': FIRST_SHOWN_SAMPLE + i})

    idle_track = {
        'key': 'idle_native', 'sourceClip': 'idle_01', 'directions': [0], 'samples': samples,
        'note': (f'15 displayed slots at {step:.4f}s across the full {duration}s clip, from the '
                 'live trace showing native sprite frames 1..15 on indices 689..703 and 688 unused. '
                 'Sample 0 duplicates sample 1 to keep the 16-entry shape.'),
    }

    plan = json.loads(RECOVERY.read_text())
    tracks = [t for t in plan.get('tracks', []) if t.get('key') != 'idle_native']
    tracks.append(idle_track)
    plan['tracks'] = tracks
    plan.setdefault('timingNotes', []).append(
        'ART-06: idle re-sampled to the 15 slots the game actually displays, so the loop wrap is '
        'one even step instead of a 0.375s jump.')
    OUT.write_text(json.dumps(plan, indent=2), encoding='utf8')

    shown = [s['seconds'] for s in samples[1:]]
    print(f'idle_01 duration {duration}s -> {DISPLAYED_SLOTS} displayed slots, step {step:.4f}s')
    print('displayed seconds:', shown)
    print(f'loop wrap: {shown[-1]} -> {shown[0]} is one {step:.4f}s step '
          f'(was a {duration - 0.375 * 15:.4f}s jump)')
    print('tracks in plan:', [t['key'] for t in tracks])
    print('wrote', OUT)


if __name__ == '__main__':
    main()
