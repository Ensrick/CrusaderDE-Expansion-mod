"""Offline native timing/donor sampling audit. No execution of the game."""
from pathlib import Path
import struct,json,hashlib
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
binary=Path('C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/Plugins/x86_64/CrusaderDE.dll')
data=binary.read_bytes();pe=struct.unpack_from('<I',data,0x3c)[0]
count=struct.unpack_from('<H',data,pe+6)[0];optional_size=struct.unpack_from('<H',data,pe+20)[0]
sections=[]
for i in range(count):
 p=pe+24+optional_size+40*i;size,rva,raw_size,raw=struct.unpack_from('<IIII',data,p+8)
 sections.append((rva,max(size,raw_size),raw))
def read(rva,size):
 for start,length,raw in sections:
  if start<=rva<start+length:return data[raw+rva-start:raw+rva-start+size]
 raise ValueError(hex(rva))
tables={}
for name,rva in [('ArcherMeleePrimary',0x32dff0),('ArcherMeleeAlternate',0x32e038),('SwordsmanMeleePrimary',0x32f028),('SwordsmanMeleeAlternate',0x32f050),('StandardDeath',0x32d1f8),('HeightFallDeath',0x32cbd0),('ArcherDraw',0x32d298),('ArcherRelease',0x32d860)]:
 raw=list(struct.unpack('512b',read(rva,512)));stop=next(i for i,v in enumerate(raw) if v<=0)
 tables[name]={'rva':hex(rva),'phases':raw[:stop],'terminal':raw[stop],'terminalCounter':stop,
  'uniquePoses':len(set(raw[:stop])),'raw40':raw[:40]}
clips=json.loads((ROOT/'output/ranger-animations.json').read_text())['clips']
donor={}
for name in ('walk_01','run_01','attack_front_01','attack_front_02','shoot_bow_01','shoot_bow_end_01','idle_01','idle_02'):
 clip=clips['soldier.ranger.'+name];times=[x['time'] for x in clip['positions']]
 donor[name]={'duration':clip['duration'],'positionKeys':len(times),'rotationKeys':len(clip['rotations']),
  'keyTimes':times,'rotationTimesMatchPositions':[p['time'] for p in clip['rotations']]==times}
mapping=json.loads((ROOT/'output/feedback-coverage/ranger-feedback-extended-mapping.json').read_text())['frames']
plan=json.loads((ROOT/'output/feedback-coverage/ranger-feedback-extended-plan.json').read_text())
manifest=json.loads((ROOT/'output/ranger-colour-frames/frames.json').read_text()) if (ROOT/'output/ranger-colour-frames/frames.json').exists() else json.loads((ROOT/'output/ranger-direct-preview/frames.json').read_text())
records={f['key']:f for f in manifest['frames']}
walk=[mapping[f'body_archer-{p*8+3}'] for p in range(16)]
mapped={}
for name in ('ArcherMeleePrimary','ArcherMeleeAlternate'):
 sequence=[]
 for counter,phase in enumerate(tables[name]['phases']):
  native=784+phase*8+3;key=mapping[f'body_archer-{native}'];track=next(t for t in plan['tracks'] if key.startswith(t['key']+'_'))
  sample=int(key.rsplit('_f',1)[1]);sequence.append({'counter':counter,'phase':phase,'nativeIndex':native,'key':key,'donorSeconds':track['samples'][sample]['seconds']})
 mapped[name]=sequence
result={'binary':str(binary),'sha256':hashlib.sha256(data).hexdigest(),'tables':tables,'donor':donor,
 'currentWalkingKeys':walk,'currentWalkingUnique':len(set(walk)),'mappedMelee':mapped,
 'donorBoneNames':[b[0] for b in json.loads((ROOT/'output/ranger-animations.json').read_text())['bones']]}
(OUT/'animation-smoothness-evidence.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ('donor','donorBoneNames')},indent=2))
print(json.dumps({k:{field:value for field,value in v.items() if field!='keyTimes'} for k,v in donor.items()},indent=2))

# Explicit private presentation tracks. These IDs never enter native atlas arrays.
visual_tracks=[];private_mapping={};contract=[]
for key,clip,count,base,hit_sample,hit_time in [
 ('melee_smooth_primary','attack_front_01',24,3000,8,.4),
 ('melee_smooth_alternate','attack_front_02',24,3200,16,.5),
 ('walk_smooth','walk_01',16,3400,None,None)]:
 duration=donor[clip]['duration'];samples=[]
 for i in range(count):
  if hit_sample is None:t=i*duration/count
  elif i<=hit_sample:t=hit_time*i/hit_sample
  else:t=hit_time+(duration-hit_time)*(i-hit_sample)/(count-1-hit_sample)
  samples.append({'seconds':t,'arrow':False})
  for d in range(8):private_mapping[f'body_archer-{base+i*8+d}']=f'{key}_d{(3-d)%8:02d}_f{i:02d}'
 visual_tracks.append({'key':key,'sourceClip':clip,'samples':samples,
  'requires':'Evaluate existing imported donor rig at exact subframe; no image interpolation; preserve approved camera/scale/shadow conventions.'})
 contract.append({'key':key,'privateBaseIndex':base,'samples':count,'nativeFacings':8,'donorDuration':duration,'hitSample':hit_sample,'hitSeconds':hit_time})
outplan=dict(plan);outplan['tracks']=list(plan['tracks'])+visual_tracks
outplan['timingNotes']=list(plan.get('timingNotes',[]))+['Private smooth tracks are selected by per-unit native phase/subphase; stock phase IDs remain unchanged.']
(OUT/'ranger-smooth-visual-plan.json').write_text(json.dumps(outplan,indent=2))
outmapping=json.loads((ROOT/'output/feedback-coverage/ranger-feedback-extended-mapping.json').read_text())
outmapping['frames'].update(private_mapping);outmapping['visualTracks']=contract
(OUT/'ranger-smooth-visual-mapping.json').write_text(json.dumps(outmapping,indent=2))
(OUT/'ranger-smooth-track-contract.json').write_text(json.dumps({'version':1,'tracks':contract,'additionalRenders':sum(len(t['samples'])*8 for t in visual_tracks)},indent=2))
