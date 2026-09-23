"""Decode the Stronghold 2 light-cavalry speech bank silently to private PCM WAVs (UNIT-05d).

Source, verified 2026-09-23 against the local Steam install:
  <SH2>/fx/sh2_speech.csv          23 FXT_CAVALRY_* rows (lines 458-480) naming 52 clips
  <SH2>/fx/military speech/        the 52 Cavalry_*.mp3 files those rows point at
The CSV names `.wav` (and the BATTLE_CRY row misspells the folder `miltary speech`); the
install ships the same basenames as `.mp3`, so the CSV is used for the event table and the
file on disk is found by basename.

FMOD is put in NOSOUND output mode before init and the clips are opened with CREATESAMPLE, so
FMOD decodes the MP3 into memory and nothing is ever played. No playback call is made.

Outputs, all ignored by git (ASSETS.md):
  output/hobilar-audio/Cavalry_*.wav   16-bit PCM, one per SH2 clip
  output/hobilar-audio/manifest.json   per-clip event, source hash, format, rms/peak
Then pack with:
  py -3.13 scripts/build-voice-pack.py --input output/hobilar-audio --glob "Cavalry_*.wav" \
      --expect 52 --out output/hobilar-audio/HobilarVoices.dat

  py -3.13 scripts/extract-hobilar-audio.py [--sh2 "<Stronghold 2 install>"]
"""
from pathlib import Path
import argparse, csv, hashlib, io, json, re, struct, sys, wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.deps'))
from fmod_toolkit.fmod import pyfmodex, subsound_to_wav  # noqa: E402

DEFAULT_SH2 = Path(r'C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2')
EXPECTED_EVENTS = 23
EXPECTED_CLIPS = 52


def clip_name(source_stem):
    """`Cavalry_battle cry1` -> `Cavalry_battle_cry1.wav` (runtime regex ^Cavalry_[A-Za-z_]+[0-9]*\\.wav$)."""
    name = re.sub(r'[^A-Za-z0-9_]', '_', source_stem) + '.wav'
    if not re.fullmatch(r'Cavalry_[A-Za-z_]+[0-9]*\.wav', name):
        raise SystemExit(f'unexpected SH2 cavalry clip name: {source_stem}')
    return name


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sh2', type=Path, default=DEFAULT_SH2)
    ap.add_argument('--out', type=Path, default=ROOT / 'output/hobilar-audio')
    args = ap.parse_args()

    table = args.sh2 / 'fx' / 'sh2_speech.csv'
    speech_dir = args.sh2 / 'fx' / 'military speech'
    events = {}
    with table.open(newline='', encoding='latin-1') as handle:
        for line_no, row in enumerate(csv.reader(handle), start=1):
            if not row or not row[0].startswith('FXT_CAVALRY_'):
                continue
            clips = [Path(cell.replace('\\', '/')).stem for cell in row[5:] if cell.strip()]
            events[row[0]] = dict(csvLine=line_no, volume=row[1], clips=clips)
    if len(events) != EXPECTED_EVENTS:
        raise SystemExit(f'expected {EXPECTED_EVENTS} FXT_CAVALRY_* events in {table}, found {len(events)}')
    by_stem = {}
    for event, info in events.items():
        for stem in info['clips']:
            if stem in by_stem:
                raise SystemExit(f'{stem} appears under both {by_stem[stem]} and {event}')
            by_stem[stem] = event
    on_disk = sorted(speech_dir.glob('Cavalry_*.mp3'))
    if len(on_disk) != EXPECTED_CLIPS or len(by_stem) != EXPECTED_CLIPS:
        raise SystemExit(f'expected {EXPECTED_CLIPS} clips; disk={len(on_disk)} csv={len(by_stem)}')
    disk_stems = {p.stem.lower(): p for p in on_disk}
    missing = [s for s in by_stem if s.lower() not in disk_stems]
    if missing:
        raise SystemExit(f'CSV clips missing on disk: {missing}')

    args.out.mkdir(parents=True, exist_ok=True)
    system = pyfmodex.System()
    system.output = pyfmodex.enums.OUTPUTTYPE.NOSOUND  # decode only; no audio device, no playback
    system.init(1, pyfmodex.flags.INIT_FLAGS.NORMAL, None)
    records = []
    try:
        for stem, event in sorted(by_stem.items(), key=lambda kv: kv[0].lower()):
            source = disk_stems[stem.lower()]
            raw = source.read_bytes()
            sound = system.create_sound(raw, pyfmodex.flags.MODE.OPENMEMORY | pyfmodex.flags.MODE.CREATESAMPLE,
                exinfo=pyfmodex.structure_declarations.CREATESOUNDEXINFO(length=len(raw)))
            try:
                data = subsound_to_wav(sound)
            finally:
                sound.release()
            with wave.open(io.BytesIO(data), 'rb') as wav:
                width, channels, rate, frames = wav.getsampwidth(), wav.getnchannels(), wav.getframerate(), wav.getnframes()
                pcm = wav.readframes(frames)
            if width != 2 or channels not in (1, 2) or len(pcm) != frames * channels * width or frames / rate < 0.05:
                raise SystemExit(f'{source.name}: unusable decode ({width}B x{channels} {rate}Hz {frames}f)')
            samples = struct.unpack(f'<{len(pcm) // 2}h', pcm)
            peak = max(abs(v) for v in samples) / 32768
            rms = (sum(v * v for v in samples) / len(samples)) ** 0.5 / 32768
            if rms <= 0:
                raise SystemExit(f'{source.name}: decoded to silence')
            name = clip_name(source.stem)
            (args.out / name).write_bytes(data)
            records.append(dict(file=name, event=event, sourceName=source.name,
                                sourceSha256=hashlib.sha256(raw).hexdigest(), sampleRate=rate,
                                channels=channels, sampleFrames=frames, seconds=round(frames / rate, 3),
                                rms=round(rms, 5), peak=round(peak, 5),
                                sha256=hashlib.sha256(data).hexdigest()))
    finally:
        system.release()
    if len({r['file'] for r in records}) != EXPECTED_CLIPS:
        raise SystemExit('clip names collided after sanitising')
    manifest = dict(
        donor='Stronghold 2 light cavalry (English)', table=str(table), tableSha256=hashlib.sha256(table.read_bytes()).hexdigest(),
        sourceFormat='MP3', decoder='pyfmodex, explicit NOSOUND output, CREATESAMPLE decode, no playback',
        eventCount=len(events), sampleCount=len(records),
        events={k: dict(csvLine=v['csvLine'], clips=[clip_name(s) for s in v['clips']]) for k, v in events.items()},
        samples=records)
    (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(json.dumps(dict(events=len(events), clips=len(records),
                          seconds=round(sum(r['seconds'] for r in records), 2), out=str(args.out)), indent=2))


if __name__ == '__main__':
    main()
