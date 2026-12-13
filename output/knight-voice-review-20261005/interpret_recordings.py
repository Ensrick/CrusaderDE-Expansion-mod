"""Second independent local ASR pass, preserving changed author wording.

This is interpretation evidence, not a requirement to match the earlier script.
Does not edit recordings, play audio or install anything.
"""
import sys, os, hashlib, json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
sys.path.insert(0,str(ROOT/'.deps/voice-audit'))
os.environ['OMP_NUM_THREADS'] = '2'
import numpy as np
from faster_whisper import WhisperModel

FF = 'C:/Users/danjo/AppData/Local/Programs/Python/Python313/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
source_records = json.loads((HERE/'source_transcripts.json').read_text(encoding='utf-8'))
modelpath = next((ROOT/'.deps/voice-audit-models/models--Systran--faster-whisper-small/snapshots').iterdir())
model = WhisperModel(str(modelpath),device='cpu',compute_type='int8',cpu_threads=2,num_workers=1)
records = []
for index, first in enumerate(source_records,1):
    path = Path(first['source'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == first['sourceSHA256']
    raw = subprocess.run([FF,'-v','error','-nostdin','-i',str(path),'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True,check=True).stdout
    samples = np.frombuffer(raw,dtype='<f4').copy()
    segments,_ = model.transcribe(samples,language='en',beam_size=5,word_timestamps=True,condition_on_previous_text=False,vad_filter=False)
    segments = list(segments)
    row = {'source':str(path),'sourceSHA256':first['sourceSHA256'],
           'firstModelText':' '.join(s['text'].strip() for s in first['segments']),
           'secondModelText':' '.join(s.text.strip() for s in segments),
           'words':[{'word':w.word.strip(),'start':w.start,'end':w.end,'probability':w.probability} for s in segments for w in s.words or []]}
    records.append(row)
    (HERE/'interpretation_second_pass.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'index':index,'time':path.name.split('T',1)[1][:8],
                      'first':row['firstModelText'],'second':row['secondModelText']}),flush=True)
