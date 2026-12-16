import sys, json, hashlib, os, subprocess
from pathlib import Path
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / '.deps/voice-audit'))
os.environ['OMP_NUM_THREADS'] = '2'
from faster_whisper import WhisperModel
import numpy as np
ff = 'C:/Users/danjo/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
out = root / 'output/mameluk-voice-review-20261004'
out.mkdir(exist_ok=True)
modelpath = next((root / '.deps/voice-audit-models/models--Systran--faster-whisper-small/snapshots').iterdir())
model = WhisperModel(str(modelpath), device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)
paths = sorted(Path('C:/Users/danjo/Downloads').glob('ElevenLabs_2026-10-04*Meisam*.mp3'))
records = []
for i, p in enumerate(paths):
    raw = subprocess.run([ff,'-v','error','-nostdin','-i',str(p),'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True,check=True).stdout
    data = np.frombuffer(raw, dtype='<f4').copy()
    segments, info = model.transcribe(data, language='ar', beam_size=5, word_timestamps=True,
        condition_on_previous_text=False, vad_filter=False)
    segments = list(segments)
    hop = 160
    rms = [float(np.sqrt(np.mean(data[j:j+hop] ** 2))) for j in range(0,len(data),hop)]
    runs = []
    start = None
    for j, value in enumerate(rms + [1]):
        if value < .003 and start is None: start = j
        if value >= .003 and start is not None:
            if j-start >= 8: runs.append([round(start*.01,3),round(j*.01,3)])
            start = None
    record = {'source':str(p), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
        'duration':len(data)/16000, 'silences':runs,
        'segments':[{'start':s.start,'end':s.end,'text':s.text,
          'words':[{'start':w.start,'end':w.end,'word':w.word,'probability':w.probability} for w in s.words or []]} for s in segments]}
    records.append(record)
    (out / 'source_transcripts.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'index':i+1,'file':p.name,'duration':record['duration'],
        'text':' '.join(s.text for s in segments)},ensure_ascii=True), flush=True)
