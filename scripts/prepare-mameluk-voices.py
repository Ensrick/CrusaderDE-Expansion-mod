"""Name the author's October 4 Mameluk takes and remove reported repetitions.

Offline only. Source MP3s are never changed. No mastering gain or installation.
Cut points are in the quiet gap after the first complete reply, cross-checked
against local Arabic word timestamps. Native slot names come from the script.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Time in the ElevenLabs source filename, slot, pinned MP3 hash, retained end.
TAKES = [
    ("02_54_14", "S1", None, None),
    ("19_53_45", "S2", None, None),
    ("19_54_44", "S3", None, None),
    ("19_55_03", "S4", None, None),
    ("19_55_56", "S5", None, None),
    ("19_56_10", "S6", None, None),
    ("19_56_27", "M1", None, None),
    ("19_56_51", "M2", None, None),
    ("19_59_21", "M4", "432cb6f8220aa5746153f17719e70a8e19fcbc430fe28bb718272ac3052f36ae", 1.02),
    ("20_00_05", "M5", "ad24639e6d81218a9e3f97aa474ea04015ea3c821cbf7f00e4928e404770f9d4", 1.85),
    ("20_01_08", "ATKA1", None, None),
    ("20_01_30", "ATKH1", "e7b34b567f4e95743956482112b5c1cee83a119f5cbc8b82445eae35586c2c4a", 1.17),
    ("20_02_07", "ATKM1", None, None),
    ("20_02_27", "ATKM2", None, None),
    ("20_02_50", "ATKM3", None, None),
    ("20_03_15", "ATKM4", None, None),
    ("20_03_31", "Disband1", None, None),
    ("20_03_53", "Moat1", "a41437422db090691d0c6dfb60542f858404984f006d135f777cc651bdeabd37", .96),
    ("20_04_17", "Recruit1", None, None),
]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save_preserving_existing(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Existing different output; choose a new folder: " + str(path))
    else:
        path.write_bytes(raw)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('C:/Users/danjo/Downloads'))
    parser.add_argument('--output', type=Path, default=Path('C:/Users/danjo/Downloads/Mameluk Rider Voices'))
    parser.add_argument('--ffmpeg', required=True)
    args = parser.parse_args()
    inventory = json.loads((ROOT / 'EXPANSION_VOICE_INVENTORY.json').read_text(encoding='utf-8'))
    unit = next(u for u in inventory['units'] if u['script'] == 'MAMELUK_RIDER_VOICE_SCRIPT.md')
    entries = {e['file']:e for e in unit['entries']}
    records = []
    args.output.mkdir(parents=True, exist_ok=True)
    originals = args.output / 'Original MP3s'
    originals.mkdir(exist_ok=True)
    for timestamp, slot, pinned, end in TAKES:
        matches = list(args.source.glob(f'ElevenLabs_2026-10-04T{timestamp}_Meisam*.mp3'))
        assert len(matches) == 1, (timestamp, matches)
        source = matches[0]
        original = source.read_bytes()
        digest = sha(original)
        if pinned:
            assert digest == pinned, source
        filename = f'MamelukRider_{slot}.wav'
        assert filename in entries
        cmd = [args.ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-i',str(source),
            '-ac','1','-ar','44100']
        full_pcm = subprocess.run(cmd + ['-f','s16le','-'], capture_output=True,check=True).stdout
        source_frames = len(full_pcm)//2
        filters = []
        if end is not None:
            assert end < source_frames / 44100
            filters = ['-af', f'atrim=end={end},afade=t=out:st={end-.005}:d=0.005']
        pcm = subprocess.run(cmd + filters + ['-f','s16le','-'], capture_output=True,check=True).stdout
        frames = len(pcm)//2
        assert frames == (round(end*44100) if end else source_frames)
        # Everything before the five-millisecond tail fade stays sample-identical.
        preserved_bytes = 2*int((end-.005)*44100) if end else len(full_pcm)
        assert pcm[:preserved_bytes] == full_pcm[:preserved_bytes]
        buffer = io.BytesIO()
        with wave.open(buffer,'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(44100)
            wav.writeframes(pcm)
        raw = buffer.getvalue()
        target = args.output / filename
        save_preserving_existing(target, raw)
        save_preserving_existing(originals / (target.stem+'.mp3'), original)
        assert source.read_bytes() == original
        with wave.open(str(target),'rb') as wav:
            assert (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes()) == (1,2,44100,frames)
        record = {'file':filename,'carrierFile':entries[filename]['carrierFile'],
            'expectedSpeech':entries[filename]['spokenText'],'source':str(source),
            'sourceSHA256':digest,'sourceDuration':round(source_frames/44100,6),
            'retainedStart':0,'retainedEnd':round(frames/44100,6),
            'trimmedRepetition':end is not None,'tailFadeMilliseconds':5 if end else 0,
            'outputSHA256':sha(raw),'outputFrames':frames}
        records.append(record)
        print(f'{filename}: {record["sourceDuration"]:.3f}s -> {record["retainedEnd"]:.3f}s',flush=True)
    missing = sorted(set(entries)-{r['file'] for r in records})
    assert missing == ['MamelukRider_M3.wav']
    manifest = {'schema':'mameluk_voice_preparation/1','date':'2026-10-04',
        'format':'mono 44100 Hz PCM16 WAV','gainChanged':False,'installed':False,
        'identification':'chronological download order cross-checked with local Arabic ASR; ASR is provisional',
        'missing':missing,'entries':records}
    (args.output/'PreparationManifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (args.output/'ClipIndex.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    readme = ('# Mameluk Rider voice takes\n\n19 named WAVs matched to the reviewed Horse Archer script.\n'
        'M3 (ننطلق!) was not found in Downloads and remains pending.\n\n'
        'M4, M5, ATKH1 and Moat1 retain only their first complete reply.\n'
        'Cut points fall in the quiet gap before repeated speech; a 5 ms tail fade\n'
        'prevents clicks. Other takes retain the entire decoded recording.\n'
        'No gain adjustment or in-game installation has been made.\n\n'
        'Original MP3s contains byte-identical named copies. The original Downloads\n'
        'files are unchanged. ClipIndex.csv and PreparationManifest.json record\n'
        'source filenames, hashes, retained durations and intended script lines.\n'
        'Local ASR assisted matching and timing; listening acceptance remains yours.\n')
    (args.output/'README.md').write_text(readme,encoding='utf-8')
    local = ROOT/'output/mameluk-voice-review-20261004'
    local.mkdir(parents=True,exist_ok=True)
    (local/'PreparationManifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: originals preserved; 19 matched takes; 4 repeat cuts; M3 pending')

if __name__ == '__main__':
    main()
