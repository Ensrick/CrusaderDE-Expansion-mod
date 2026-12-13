"""Prepare named Knight WAVs and trim user-reported repeated speech.

Reads only pinned source MP3s; originals are copied byte-for-byte, never edited.
No gain adjustment, game launch or installation. Download numbering follows
the October 4 chat's final 29-line list; 27 and 28 are intentionally omitted.
"""
import csv, hashlib, io, json, subprocess, wave
from pathlib import Path

HERE = Path(__file__).parent
DEST = Path('C:/Users/danjo/Downloads/Knight Voice Recordings 2026-10-05')
FF = 'C:/Users/danjo/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
# Source filename timestamp, numbered prompt, output suffix, planned speech.
TAKES = [
    ('04_48_06',1,'Recruit1','Sworn to serve!'),
    ('04_48_40',2,'s1','Prepared, my lord!'),
    ('04_48_57',3,'s2','Name your foe!'),
    ('04_49_12',4,'s3',"I'm listening, sire!"),
    ('04_49_48',5,'s4','Ready to prevail!'),
    ('04_51_08',6,'s5','What needs defending?'),
    ('04_51_45',7,'s6','Your will, lord?'),
    ('04_52_16',8,'Foot_m1','Advancing as ordered!'),
    ('04_52_53',9,'Foot_m2','Taking that ground!'),
    ('04_53_26',10,'Foot_m3','Onward, at once!'),
    ('04_54_52',11,'Foot_m4',"That way's blocked!"),
    ('04_55_25',12,'Foot_m5',"I'll march gladly!"),
    ('04_55_40',13,'Mounted_m1','Spurring onward, sire!'),
    ('04_56_12',14,'Mounted_m2','Away at speed!'),
    ('04_56_52',15,'Mounted_m3','Riding as commanded!'),
    ('04_57_19',16,'Mounted_m4','No passage there!'),
    ('04_58_21',19,'Foot_ATKW2',"I'll break them!"),
    ('04_58_49',20,'Foot_ATKW3','Yield or fall!'),
    ('04_59_22',21,'Foot_ATKW4','God, strengthen me!'),
    ('04_59_42',22,'Mounted_ATKW1','Thunder through them!'),
    ('05_00_11',23,'Mounted_ATKW2','Scatter their ranks!'),
    ('05_00_32',24,'Mounted_ATKW3','Smash through them!'),
    ('05_01_37',25,'Mounted_ATKW4','God, grant victory!'),
    ('05_01_48',26,'Moat1','Digging? Beneath me!'),
    ('05_02_09',29,'Disband1','My service ends?'),
]
CUTS = {19:1.24}  # Quiet gap 1.11..1.37; second reply begins about 1.36.

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_new_or_same(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Existing output differs; preserve it: '+str(path))
    else:
        path.write_bytes(data)

def main():
    observations = json.loads((HERE/'source_transcripts.json').read_text(encoding='utf-8'))
    by_time = {Path(r['source']).name.split('T',1)[1][:8]:r for r in observations}
    DEST.mkdir(exist_ok=True)
    originals = DEST/'Original MP3s'; originals.mkdir(exist_ok=True)
    rows = []
    for time, number, suffix, expected in TAKES:
        observation = by_time[time]; source = Path(observation['source'])
        original = source.read_bytes(); digest = sha(original)
        assert digest == observation['sourceSHA256'], 'Source changed after inspection: '+str(source)
        cmd = [FF,'-hide_banner','-loglevel','error','-nostdin','-i',str(source),'-ac','1','-ar','44100']
        full = subprocess.run(cmd+['-f','s16le','-'],capture_output=True,check=True).stdout
        end = CUTS.get(number); filters = []
        if end is not None:
            assert end < len(full)/88200
            assert any(a+.01 < end < b-.01 for a,b in observation['quietIntervals'])
            filters = ['-af',f'atrim=end={end},afade=t=out:st={end-.005}:d=0.005']
        pcm = subprocess.run(cmd+filters+['-f','s16le','-'],capture_output=True,check=True).stdout
        assert len(pcm)//2 == (round(end*44100) if end else len(full)//2)
        preserved = int((end-.005)*44100)*2 if end else len(full)
        assert pcm[:preserved] == full[:preserved]
        target = DEST/f'{number:02d}_Knight_{suffix}.wav'
        buffer = io.BytesIO()
        with wave.open(buffer,'wb') as wav:
            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(44100); wav.writeframes(pcm)
        raw = buffer.getvalue(); write_new_or_same(target,raw)
        write_new_or_same(originals/(target.stem+'.mp3'),original)
        assert source.read_bytes() == original
        with wave.open(str(target),'rb') as wav:
            assert (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes()) == (1,2,44100,len(pcm)//2)
        rows.append({'number':number,'file':target.name,'plannedSpeech':expected,
                     'provisionalASR':' '.join(s['text'].strip() for s in observation['segments']),
                     'source':str(source),'sourceSHA256':digest,'sourceSeconds':len(full)/88200,
                     'retainedSeconds':len(pcm)/88200,'trimmedRepetition':end is not None,
                     'tailFadeMilliseconds':5 if end else 0,'outputSHA256':sha(raw)})
        print(f'{number:02d} {target.name}: {len(full)/88200:.3f}s -> {len(pcm)/88200:.3f}s',flush=True)
    assert len({r['sourceSHA256'] for r in rows}) == len(rows)
    manifest = {'schema':'knight_voice_preparation/1','date':'2026-10-05',
                'expectedRecordings':27,'recordingsPresent':len(rows),
                'intentionalOmissions':[27,28],
                'missing':[{'number':17,'slot':'Mounted_m5','plannedSpeech':'Beyond the horizon!'},
                           {'number':18,'slot':'Foot_ATKW1','plannedSpeech':'Meet your match!'}],
                'format':'mono 44100 Hz PCM16 WAV','gainChanged':False,'installed':False,
                'identification':'Chronological order and independent local ASR; machine wording is provisional. Existing take wording is preserved.',
                'entries':rows}
    encoded = (json.dumps(manifest,indent=2)+'\n').encode('utf-8')
    write_new_or_same(DEST/'PreparationManifest.json',encoded)
    write_new_or_same(HERE/'PreparationManifest.json',encoded)
    table = io.StringIO(newline=''); writer = csv.DictWriter(table,fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    write_new_or_same(DEST/'ClipIndex.csv',table.getvalue().encode('utf-8-sig'))
    print('PASS: 25 distinct recordings prepared; #19 repeated reply removed; #17/#18 missing; #27/#28 intentionally omitted; originals unchanged.')

if __name__ == '__main__':
    main()
