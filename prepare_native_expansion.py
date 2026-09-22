"""Create or merge a bounded, evidence-based Ranger native-animation expansion."""
from pathlib import Path
import argparse,json

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--merge',action='store_true')
args=parser.parse_args()
animations=json.loads((ROOT/'output/ranger-animations.json').read_text())['clips']
def duration(clip):return animations['soldier.ranger.'+clip]['duration']
tracks=[
    {'key':'run_native','sourceClip':'run_01','samples':[{'seconds':i*duration('run_01')/16,'arrow':False} for i in range(16)]},
    {'key':'idle_native','sourceClip':'idle_01','directions':[0],
     'samples':[{'seconds':i*duration('idle_01')/16,'arrow':False} for i in range(16)]},
    # The donor cycle starts already aimed, then reaches for a new arrow. Use
    # 0.25s onward for the native eight-pose draw stage, ending fully drawn.
    {'key':'draw_native','sourceClip':'shoot_bow_01',
     'samples':[{'seconds':0.25+i*(duration('shoot_bow_01')-0.25)/7,'arrow':True} for i in range(8)]},
    {'key':'aim_native','sourceClip':'shoot_bow_end_01','samples':[{'seconds':0,'arrow':True}]},
    # Native phase6 creates the projectile. Donor XML puts bow release at
    # 0.03s: keep the preceding five native poses taut, then release/recover.
    {'key':'release_native','sourceClip':'shoot_bow_end_01',
     'samples':[{'seconds':0,'arrow':True} for _ in range(5)]+[
         {'seconds':0.03,'arrow':False},{'seconds':0.065,'arrow':False},{'seconds':duration('shoot_bow_end_01'),'arrow':False}]}
]
plan={'version':1,'provisional':True,'tracks':tracks,
      'timingNotes':['Draw begins at donor0.25s to omit the previous shot/recovery pose.',
                     'Release nativephase6 is donor0.03s, matching the native projectile trigger and donor release event.']}
(ROOT/'output/ranger-native-expansion-plan.json').write_text(json.dumps(plan,indent=2))

mapping={}
for index in range(128):
    mapping[f'body_archer-{index}']=f'walk_01_d{(3-index%8)%8:02d}_f{(index//8)//2:02d}'
for first,count,key in [(128,128,'run_native'),(256,64,'draw_native'),(320,8,'aim_native'),(384,64,'release_native')]:
    for index in range(first,first+count):
        mapping[f'body_archer-{index}']=f'{key}_d{(3-index%8)%8:02d}_f{(index-first)//8:02d}'
for index in range(688,704):
    mapping[f'body_archer-{index}']=f'idle_native_d00_f{index-688:02d}'
document={'provisional':True,'pixelsPerUnit':82,'frames':mapping,
    'coverage':{'walk':[0,127],'run':[128,255],'draw':[256,319],'normalAim':[320,327],
                'normalRelease':[384,447],'frontIdle':[688,703]},
    'nativeEvidence':{
        'draw':'ArcherUpdate RVA1408B0 table32D298 phases1..8; image=0xF9+phase*8+direction; sprite=image-1.',
        'aim':'RVA140A22 table32D478 first phase1; normal image=0x139+phase*8+direction.',
        'release':'RVA140BD7 table32D860 phases1..8; normal image=0x179+phase*8+direction. RVA140C77 compares phase6 before projectile path.',
        'idle':'State8 RVA1411CE, tables32D890/32D8D0 phases1..16, sprite=0x2B0+phase-1.',
        'run':'Original sprite contact sheet sheet-1-257-s8.png establishes16run poses after16walk poses; 8interleaved facings.',
        'observedRuntime':'Headless trace ranger-frames.csv records native indices0 and690 for Ranger; baseline archer688.'},
    'limitations':['Camera/light/PPU82 remain provisional.','Draw and idle are retimed donor actions, not identical native poses.',
        'Non-horizontal aiming/release, crouch, melee, deaths and all alternate frames remain unmapped.',
        'No native attack trace or in-game firing validation has occurred.']}
(ROOT/'output/ranger-native-expanded-mapping.json').write_text(json.dumps(document,indent=2))
if args.merge:
    old=json.loads((ROOT/'output/ranger-frames/frames.json').read_text())
    new=json.loads((ROOT/'output/ranger-expansion-renders/frames.json').read_text())
    wanted=set(mapping.values())
    merged=[]
    for source_dir,manifest in [('ranger-frames',old),('ranger-expansion-renders',new)]:
        for frame in manifest['frames']:
            if frame['key'] not in wanted:continue
            item=dict(frame)
            item['image']='../'+source_dir+'/'+item['image']
            if item['mask']:item['mask']='../'+source_dir+'/'+item['mask']
            merged.append(item)
    assert {frame['key'] for frame in merged}==wanted
    out=ROOT/'output/ranger-expanded-frames'
    out.mkdir(exist_ok=True)
    (out/'frames.json').write_text(json.dumps({'version':1,'provisional':True,'frames':merged,
        'camera':new['camera'],'directions':8},indent=2))
    print('MERGED',len(merged),'semantic frames for',len(mapping),'native entries')
else:
    print('PLAN',sum(len(t['samples'])*len(t.get('directions',range(8))) for t in tracks),'renders; mapping',len(mapping))
