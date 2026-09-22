"""Prepare/merge one verified native death range without changing the 408-frame atlas."""
from pathlib import Path
import argparse
import json
from read_ranger_animations import read_animation

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--merge', action='store_true')
args = parser.parse_args()
animations = read_animation(ROOT/'source-assets/animations/characters/soldier_master.anim',
                            'soldier.generic.death_arrow_1')
(ROOT/'output/ranger-shared-death-animations.json').write_text(json.dumps(animations, indent=2))
clip = animations['clips']['soldier.generic.death_arrow_1']
plan = {'version':1, 'provisional':True, 'tracks':[
    {'key':'death_native', 'sourceClip':'soldier.generic.death_arrow_1',
     'samples':[{'seconds':i*clip['duration']/23, 'arrow':False} for i in range(24)]}],
    'timingNotes':['Resample the full donor death clip over 24 native poses; the last pose also services native corpse fading.',
                   'Shared Soldier local motion is retargeted relative to each skeleton rest pose.']}
(ROOT/'output/ranger-death-expansion-plan.json').write_text(json.dumps(plan, indent=2))
mapping = json.loads((ROOT/'output/ranger-native-expanded-mapping.json').read_text())
for index in range(1176,1368):
    mapping['frames'][f'body_archer-{index}'] = f'death_native_d{(3-index%8)%8:02d}_f{(index-1176)//8:02d}'
mapping['coverage']['standardDeath111'] = [1176,1367]
mapping['nativeEvidence']['standardDeath111'] = (
    'ArcherFSM RVA13F540 case111, table32D1F8 phases1..24: image=1169+phase*8+direction. '
    'The renderer subtracts one, giving1176..1367. Phase24/final corpse=1360+direction. '
    'Phases1..23 each occur once, phase24 repeats four entries, then terminator0. '
    'Local original sprite contact sheet corroborates the falling/corpse sequence.')
mapping['limitations'] = [
    'Camera/light/PPU82 remain provisional; no baked ground shadows.',
    'Draw, idle and death are retimed real donor actions, not identical native motion.',
    'Shared Soldier death is rest-relative retargeted to Ranger dimensions; not compared against the donor runtime.',
    'The state7 directional-idle formula and authored sprite boundaries disagree; that range remains excluded.',
    'Angled aiming/release, crouch, melee and other death states remain unsupported.',
    'No separate alternate x artwork is supplied: the runtime reuses a supported primary entry for alternate requests.',
    'This new death atlas has offline validation only; it has not been installed or tested in-game.']
(ROOT/'output/ranger-native-death-mapping.json').write_text(json.dumps(mapping, indent=2))
if args.merge:
    wanted = set(mapping['frames'].values())
    merged_by_key = {}
    camera_profiles = []
    for folder in ['ranger-expanded-frames', 'ranger-death-renders', 'ranger-death-padding-renders']:
        directory = ROOT/'output'/folder
        manifest = json.loads((directory/'frames.json').read_text())
        camera_profiles.append({'source':folder, 'camera':manifest['camera']})
        for frame in manifest['frames']:
            if frame['key'] not in wanted:
                continue
            item = dict(frame)
            item['image'] = '../'+folder+'/'+item['image']
            if item['mask']:
                item['mask'] = '../'+folder+'/'+item['mask']
            # The last source contains re-renders of clipped death poses on a
            # larger transparent canvas, preserving pixels/world-unit scale.
            merged_by_key[item['key']] = item
    merged = list(merged_by_key.values())
    assert len(merged) == len(wanted) == 536
    assert {frame['key'] for frame in merged} == wanted
    out = ROOT/'output/ranger-death-expanded-frames'
    out.mkdir(exist_ok=True)
    (out/'frames.json').write_text(json.dumps({'version':1, 'provisional':True,
        'frames':merged, 'cameraProfiles':camera_profiles, 'directions':8}, indent=2))
    print('MERGED',len(merged),'semantic frames for',len(mapping['frames']),'native entries')
else:
    print('PLAN 192 death renders; mapping',len(mapping['frames']))
