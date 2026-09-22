"""Prepare a separate24-pose alternate-stab plan with uniform two-update playback.

The established plan and contract remain unchanged. Only the alternate track's
sample times change; track names, counts, facings and private sprite IDs stay fixed.
No rendering, packing, installation or game launch is performed.
"""
from pathlib import Path
import argparse
import copy
import json
import math

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, default=ROOT / 'output/color-detail-review/ranger-smooth-visual-plan.json')
    parser.add_argument('--contract', type=Path, default=ROOT / 'output/color-detail-review/ranger-smooth-track-contract.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'output/stab-recovery-review')
    args = parser.parse_args()
    original_plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
    original_contract = json.loads(args.contract.read_text(encoding='utf-8-sig'))
    plan, contract = copy.deepcopy(original_plan), copy.deepcopy(original_contract)
    key = 'melee_smooth_alternate'
    tracks = [item for item in plan['tracks'] if item['key'] == key]
    definitions = [item for item in contract['tracks'] if item['key'] == key]
    if len(tracks) != 1 or len(definitions) != 1:
        raise ValueError('Expected exactly one alternate track in both source files')
    track, definition = tracks[0], definitions[0]
    if len(track['samples']) != 24 or definition['samples'] != 24 or definition['privateBaseIndex'] != 3200:
        raise ValueError('Unexpected baseline alternate sample count or private IDs')
    duration = float(definition['donorDuration'])
    hit_time, hit_sample = .5, 8
    if not math.isclose(duration, 1.1666667461395264, abs_tol=1e-7) or definition['hitSeconds'] != hit_time:
        raise ValueError('Unexpected donor alternate duration/impact marker')
    for index, sample in enumerate(track['samples']):
        sample['seconds'] = (hit_time * index / hit_sample if index <= hit_sample else
                             hit_time + (duration - hit_time) * (index - hit_sample) / (23 - hit_sample))
    definition['hitSample'] = hit_sample
    contract['version'] = 2
    plan['animationTiming'] = {'alternateMeleeHitSample': hit_sample}
    contract['animationTiming'] = {'alternateMeleeHitSample': hit_sample}
    plan.setdefault('timingNotes', []).append(
        'Alternate smooth art now places source0.5s at sample8; use atlas-declared hitSample8 selection. '
        'The existing exact-Ranger native48-update cycle/32-update recovery remains unchanged: '
        'all24 alternate samples hold2 updates. Missing atlas timing metadata retains legacy hitSample16.')
    for original, changed in zip(original_plan['tracks'], plan['tracks']):
        if original['key'] != key and original != changed:
            raise AssertionError('An unrelated render track changed')
    for original, changed in zip(original_contract['tracks'], contract['tracks']):
        if original['key'] != key and original != changed:
            raise AssertionError('An unrelated contract track changed')
    args.output.mkdir(parents=True, exist_ok=True)
    paths = (args.output / 'recovery-visual-plan.json', args.output / 'recovery-visual-contract.json')
    for path, document in zip(paths, (plan, contract)):
        if path.resolve() in (args.plan.resolve(), args.contract.resolve()):
            raise ValueError('Refusing to overwrite an original baseline input')
        path.write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'plan': str(paths[0]), 'contract': str(paths[1]), 'samples': 24,
                      'hitSample': hit_sample, 'hitSeconds': hit_time, 'endSeconds': duration,
                      'unrelatedTracksUnchanged': True, 'nativeTotalUpdates': 48, 'nativeRecoveryUpdates': 32}))


if __name__ == '__main__':
    main()
