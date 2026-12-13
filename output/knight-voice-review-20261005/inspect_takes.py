"""Read October 5 Rob recordings with local English ASR; never play or edit sources."""
import sys, json, hashlib, os, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.deps/voice-audit'))
os.environ['OMP_NUM_THREADS'] = '2'
from faster_whisper import WhisperModel
import numpy as np

FF = 'C:/Users/danjo/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
OUT = Path(__file__).parent
modelpath = next((ROOT / '.deps/voice-audit-models/models--Systran--faster-whisper-base.en/snapshots').iterdir())
model = WhisperModel(str(modelpath), device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)
records = []
for index, source in enumerate(sorted(Path('C:/Users/danjo/Downloads').glob('ElevenLabs_2026-10-05*Rob*.mp3')), 1):
    raw = subprocess.run([FF, '-v', 'error', '-nostdin', '-i', str(source), '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True, check=True).stdout
    samples = np.frombuffer(raw, dtype='<f4').copy()
    segments, info = model.transcribe(samples, language='en', beam_size=5, word_timestamps=True, condition_on_previous_text=False, vad_filter=False)
    segments = list(segments)
    rms = [float(np.sqrt(np.mean(samples[j:j+160] ** 2))) for j in range(0, len(samples), 160)]
    runs, start = [], None
    for j, value in enumerate(rms + [1]):
        if value < .003 and start is None: start = j
        if value >= .003 and start is not None:
            if j-start >= 8: runs.append([round(start*.01, 3), round(j*.01, 3)])
            start = None
    record = {'source':str(source), 'sourceSHA256':hashlib.sha256(source.read_bytes()).hexdigest(),
              'duration':len(samples)/16000, 'quietIntervals':runs,
              'segments':[{'start':s.start, 'end':s.end, 'text':s.text,
                           'words':[{'start':w.start, 'end':w.end, 'word':w.word, 'probability':w.probability} for w in s.words or []]} for s in segments]}
    records.append(record)
    (OUT / 'source_transcripts.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    print(json.dumps({'index':index, 'source':source.name, 'seconds':record['duration'],
                      'text':' '.join(s.text for s in segments)}), flush=True)
