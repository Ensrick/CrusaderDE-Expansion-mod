"""Independent file-integrity checks and silent transcription of the trimmed take."""
import sys, os, json, hashlib, subprocess, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'.deps/voice-audit'))
os.environ['OMP_NUM_THREADS'] = '2'
import numpy as np
from faster_whisper import WhisperModel

DEST = Path('C:/Users/danjo/Downloads/Knight Voice Recordings 2026-10-05')
FF = 'C:/Users/danjo/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
manifest = json.loads((DEST/'PreparationManifest.json').read_text(encoding='utf-8'))
rows = []
for row in manifest['entries']:
    source = Path(row['source'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == row['sourceSHA256']
    path = DEST/row['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == row['outputSHA256']
    with wave.open(str(path),'rb') as wav:
        assert (wav.getnchannels(),wav.getsampwidth(),wav.getframerate()) == (1,2,44100)
        pcm = np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2').astype(np.int32)
    assert len(pcm)/44100 == row['retainedSeconds']
    rows.append({'number':row['number'],'seconds':len(pcm)/44100,
                 'peakSample':int(np.abs(pcm).max()),'clippedSamples':int((np.abs(pcm)>=32767).sum()),
                 'lastSample':int(pcm[-1])})

modelpath = next((ROOT/'.deps/voice-audit-models/models--Systran--faster-whisper-small/snapshots').iterdir())
model = WhisperModel(str(modelpath),device='cpu',compute_type='int8',cpu_threads=2,num_workers=1)
trimmed = DEST/'19_Knight_Foot_ATKW2.wav'
raw = subprocess.run([FF,'-v','error','-nostdin','-i',str(trimmed),'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True,check=True).stdout
samples = np.frombuffer(raw,dtype='<f4').copy()
segments, _ = model.transcribe(samples,language='en',beam_size=5,word_timestamps=True,condition_on_previous_text=False,vad_filter=False)
segments = list(segments); text = ' '.join(s.text.strip() for s in segments)
assert text.lower().count('break') == 1, text
assert not any(r['clippedSamples'] for r in rows), rows
report = {'verifiedFiles':len(rows),'originalSourcesUnchanged':True,
          'trimmed19TranscriptProvisional':text,'rows':rows,
          'missingNumbers':[17,18],'intentionalOmissions':[27,28],
          'liveListeningVerified':False,'installed':False}
(Path(__file__).parent/'prepared_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'filesVerified':len(rows),'trimmed19Transcript':text,'clippedSamples':sum(r['clippedSamples'] for r in rows),'originalsUnchanged':True,'missingNumbers':[17,18]}),flush=True)
