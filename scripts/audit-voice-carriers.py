"""Read the installed DE speech table and troop files without launching or playing audio."""
import hashlib
import json
import re
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition')
DATA = GAME / 'Stronghold Crusader Definitive Edition_Data'
PINNED = 'fbcb93195fc7efca9bdac5204852efdd76f9818f59a6711750d77c9cef2831e2'
CARRIERS = {'Horse Archer': (74,17,'Ahorse'), 'Knight': (28,6,'Knight'),
            'Archer': (22,0,'Arch'), 'Bedouin Skirmisher': (82,22,'Bedouin')}

def main():
    raw = (DATA / 'Plugins/x86_64/CrusaderDE.dll').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINNED, 'Unsupported native DLL'
    pe = struct.unpack_from('<I',raw,60)[0]
    count = struct.unpack_from('<H',raw,pe+6)[0]
    sec = pe+24+struct.unpack_from('<H',raw,pe+20)[0]
    sections = [struct.unpack_from('<IIII',raw,sec+i*40+8) for i in range(count)]
    def offset(rva):
        for _,va,size,pos in sections:
            if va <= rva < va+size: return pos+rva-va
        raise ValueError(hex(rva))
    result = {'nativeSha256':PINNED,'tableRva':'0x2AD298','rowStride':336,'carriers':{}}
    for label,(unit,column,prefix) in CARRIERS.items():
        rows=[]
        for row in range(42):
            base=0x2ad290+row*336
            variants=struct.unpack_from('<I',raw,offset(base))[0]
            ptr=struct.unpack_from('<Q',raw,offset(base+8+column*8))[0]
            pos=offset(ptr-0x180000000)
            name=raw[pos:raw.index(b'\0',pos)].decode('ascii')
            rows.append({'row':row,'variantsAtEntry':variants,'nativeFile':name})
        files=[]
        for path in sorted((DATA / 'StreamingAssets/EnglishSpeech/Troops').glob(prefix+'_*.wav')):
            with wave.open(str(path),'rb') as wav:
                seconds=wav.getnframes()/wav.getframerate()
            files.append({'file':path.name,'seconds':round(seconds,4),
                          'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
        result['carriers'][label]={'unitType':unit,'column':column,'rows':rows,'installedFiles':files}
        print(f'{label}: {len(files)} installed WAVs; speech column {column}')
    out=ROOT / 'output/voice-carrier-audit'
    out.mkdir(parents=True,exist_ok=True)
    (out/'native_inventory.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(out/'native_inventory.json')
    inventory = ROOT / 'EXPANSION_VOICE_INVENTORY.json'
    if inventory.exists():
        draft = json.loads(inventory.read_text(encoding='utf-8'))
        if draft.get('schema') != 'expansion_voice_draft/2': return
        total = 0
        for unit in draft['units']:
            entries = unit['entries']
            expected = {f['file'] for f in result['carriers'][unit['carrier']]['installedFiles']}
            actual = {e['carrierFile'] for e in entries if e['carrierFile']}
            assert actual == expected, (unit['script'], expected-actual, actual-expected)
            assert len(entries) == len(expected)+1 == unit['clips']
            assert len({e['file'] for e in entries}) == len(entries)
            assert sum(e['customRecruitment'] for e in entries) == 1
            script = (ROOT / unit['script']).read_text(encoding='utf-8')
            prompts = {}
            for line in script.splitlines():
                if not line.startswith('| '): continue
                cells = [v.strip() for v in line.strip('|').split('|')]
                if not cells[0].endswith('.wav'): continue
                match = re.fullmatch(r'\[(.*?)\]\s*(.*)',cells[-1])
                assert match, line
                prompts[cells[0]] = (cells[1],match[2],[v.strip() for v in re.split(r'[,،]', match[1])])
            assert set(prompts) == {e['file'] for e in entries}
            for entry in entries:
                native,spoken,cues = prompts[entry['file']]
                assert spoken == entry['spokenText'] and cues == entry['directions']
                assert 1 <= len(spoken.split()) <= 3 and len(cues) == 3
                if entry['carrierFile']:
                    assert native == entry['carrierFile']
                    assert entry['file'].split('_',1)[1] == native.split('_',1)[1]
            total += len(entries)
            print(f"PASS {unit['script']}: exact carrier slots, short replies, inventory matches script")
        assert total == draft['totalPrompts'] == 109

if __name__=='__main__':main()
