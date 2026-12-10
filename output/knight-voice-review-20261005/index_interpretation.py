"""Index actual recorded wording without changing any audio.

Content and chronology support provisional roles; the original draft wording
is reference material, not a requirement for a replacement take to count.
"""
import csv
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).parent
DEST = Path('C:/Users/danjo/Downloads/Knight Voice Recordings 2026-10-05')

TEXT = {
    1: 'Sworn to serve!', 2: 'Prepared, my lord!', 3: 'Name your foe!',
    4: "I'm listening, sire!", 5: 'We shall prevail!', 6: 'I stand ready!',
    7: 'Your will, my lord?', 8: 'Advancing as ordered!',
    9: 'Taking that ground!', 10: 'Onward, at once!',
    11: 'The way is blocked!', 12: "I'll march gladly!",
    13: 'Spurring onward, sire!', 14: 'Away, at speed!',
    15: 'Ride to victory!', 16: 'No passage there!',
    19: "I'll break them!", 20: 'Yield or fall!', 21: 'God, give me might!',
    22: 'Thunder through them!', 23: 'Shatter their ranks!',
    24: 'Trample the enemy!', 25: 'Ride to glory!',
    26: 'Digging? Beneath me!', 29: 'My service ends?',
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

manifest = json.loads((DEST/'PreparationManifest.json').read_text(encoding='utf-8'))
second = json.loads((HERE/'interpretation_second_pass.json').read_text(encoding='utf-8'))
by_hash = {row['sourceSHA256']: row for row in second}
rows = []
for entry in manifest['entries']:
    number = entry['number']
    assert digest(Path(entry['source'])) == entry['sourceSHA256']
    assert digest(DEST/entry['file']) == entry['outputSHA256']
    evidence = by_hash[entry['sourceSHA256']]
    role = entry['file'].removesuffix('.wav').split('_Knight_', 1)[1]
    note = 'Punctuation editorial; numbering and exact slot provisional.'
    if number == 2:
        note += ' Models differ on Prepare/Prepared; larger pass reads Prepared.'
    if number == 23:
        note += ' First word uncertain: both models produce Shutter; Shatter is a contextual inference. Scatter also requires checking.'
    if number == 25:
        note += ' Attack assignment follows sequence; wording could also serve as mounted movement.'
    if number == 19:
        note += ' Source repeats phrase twice; prepared WAV retains one, independently transcribed.'
    entry['recordedSpeech'] = TEXT[number]
    entry['recordedSpeechUncertain'] = number in (2, 23)
    entry['secondPassASR'] = evidence['secondModelText']
    entry['slotAssignmentProvisional'] = True
    entry['interpretationNote'] = note
    rows.append({
        'originalPromptNumberProvisional': number,
        'proposedSlot': role,
        'recordedSpeech': TEXT[number],
        'originalDraftSpeech': entry['plannedSpeech'],
        'file': entry['file'],
        'baseModelSourceTranscript': evidence['firstModelText'],
        'smallModelSourceTranscript': evidence['secondModelText'],
        'note': note,
    })

manifest['schema'] = 'knight_voice_preparation/2'
manifest['identification'] = 'Two local ASR passes, semantic role and recording chronology. Changed wording counts as a valid take. Exact prompt numbering and role assignments remain provisional; punctuation is editorial.'
manifest['missingBasis'] = 'Likely unfilled original slots under the proposed role assignments, not failure to match the original wording. Ride to glory could alternatively cover mounted movement.'
for gap in manifest['missing']:
    gap['status'] = 'provisional_unfilled_slot'
manifest['roleCoverageProvisional'] = [
    {'role': 'Recruitment', 'expected': 1, 'present': 1},
    {'role': 'Selection', 'expected': 6, 'present': 6},
    {'role': 'Foot movement', 'expected': 5, 'present': 5},
    {'role': 'Mounted movement', 'expected': 5, 'present': 4},
    {'role': 'Foot attack', 'expected': 4, 'present': 3},
    {'role': 'Mounted attack', 'expected': 4, 'present': 4},
    {'role': 'Moat refusal', 'expected': 1, 'present': 1},
    {'role': 'Disband', 'expected': 1, 'present': 1},
]
assert sum(r['present'] for r in manifest['roleCoverageProvisional']) == 25
assert sum(r['expected'] for r in manifest['roleCoverageProvisional']) == 27

for name in ('PreparationManifest.json', 'ClipIndex.csv'):
    before = DEST/(name+'.before-interpretation')
    if not before.exists():
        before.write_bytes((DEST/name).read_bytes())

encoded = (json.dumps(manifest, indent=2)+'\n').encode('utf-8')
(DEST/'PreparationManifest.json').write_bytes(encoded)
(HERE/'PreparationManifest.json').write_bytes(encoded)
table = io.StringIO(newline='')
writer = csv.DictWriter(table, fieldnames=list(manifest['entries'][0]))
writer.writeheader()
writer.writerows(manifest['entries'])
(DEST/'ClipIndex.csv').write_bytes(table.getvalue().encode('utf-8-sig'))

table = io.StringIO(newline='')
writer = csv.DictWriter(table, fieldnames=list(rows[0]))
writer.writeheader()
writer.writerows(rows)
for root in (HERE, DEST):
    (root/'InterpretedClipIndex.csv').write_bytes(table.getvalue().encode('utf-8-sig'))
    (root/'AudioInterpretation.json').write_text(json.dumps({
        'method': 'Silent local base.en and small ASR; no live listening.',
        'sourceCount': len(rows),
        'audioFilesChanged': False,
        'coverage': manifest['roleCoverageProvisional'],
        'exactSlotMappingProvisional': True,
        'entries': rows,
    }, indent=2)+'\n', encoding='utf-8')
print('PASS: Indexed actual wording of 25 takes; all source and prepared audio hashes unchanged. Exact slot mapping marked provisional.')
