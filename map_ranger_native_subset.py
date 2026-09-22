"""Build only the offline-confirmed walk and front-idle archer frame mapping.

Walk frame numbers/directions are observed in original sprites and corroborated
by native assembly. Donor phase choice is explicit resampling, not a claim of
exact source/destination animation timing equivalence.
"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
frames={}
for index in range(128):
    direction=(3-index%8)%8
    native_phase=index//8
    donor_phase=native_phase//2
    frames[f'body_archer-{index}']=f'walk_01_d{direction:02d}_f{donor_phase:02d}'
for index in range(688,704):
    frames[f'body_archer-{index}']='idle_01_d00_f00'
mapping={'provisional':True,'pixelsPerUnit':82,'supportedRanges':[
    {'first':0,'last':127,'nativeAction':'walk','nativePhases':16,'donorPhases':8,
     'resampling':'donorPhase = floor(nativePhase/2)', 'donorDirection':'(3 - (nativeIndex % 8)) mod 8'},
    {'first':688,'last':703,'nativeAction':'front idle/look-around','donorAction':'static front idle',
     'resampling':'all 16 native idle poses use donor idle_01_d00_f00'}],
    'evidence':[
      'Original extracted contact sheets: output/de-archer-ordered/sheet-0-64-s1.png and sheet-1-257-s8.png.',
      'Original idle contact sheet: output/de-archer-ordered/sheet-640-728-s1.png.',
      'Native ArcherUpdate RVA13F540, state8 RVA1411CE; table RVAs32D890/32D8D0 contain phases1..16.',
      'Native idle frame formula at RVA1412CC: image=0x2B0+phase; managed renderer index=image-1.',
      'Facing independently checked on enlarged original sprites: native slot3=front,1=right,7=back,5=left.'
    ],'limitations':[
      '30-degree camera, lighting and PPU82 silhouette scale are provisional.',
      'Only walk and front idle are mapped; unmapped primary and all alternate frames require fallback.',
      'Native idle look-around is intentionally simplified to one static donor idle pose.',
      'No gameplay attack timing or in-game appearance validation is claimed.'
    ],'frames':frames}
path=ROOT/'output/ranger-native-subset-mapping.json'
path.write_text(json.dumps(mapping,indent=2))
print(path,len(frames))
