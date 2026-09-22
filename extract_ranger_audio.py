"""Decode the installed donor Ranger bank silently to private PCM WAV assets.

FMOD is explicitly put in NOSOUND mode before initialization. No playback call
is made. The bank's actual sample names are preserved for event classification.
"""
from pathlib import Path
import hashlib,io,json,re,struct,sys,wave,zipfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
import numpy as np
from fmod_toolkit.fmod import pyfmodex,subsound_to_wav

bank=ROOT/'source-assets/sound/en/milspeech_ranger_def.fsb'
if not bank.exists():
    with zipfile.ZipFile(ROOT/'output/shc2-en.zip') as archive:
        bank.parent.mkdir(parents=True,exist_ok=True)
        bank.write_bytes(archive.read('sound/en/milspeech_ranger_def.fsb'))
raw=bank.read_bytes()
assert raw[:4]==b'FSB5'
expected=struct.unpack_from('<I',raw,8)[0]
out=ROOT/'output/ranger-audio';out.mkdir(exist_ok=True)
system=pyfmodex.System()
system.output=pyfmodex.enums.OUTPUTTYPE.NOSOUND
system.init(1,pyfmodex.flags.INIT_FLAGS.NORMAL,None)
sound=system.create_sound(raw,pyfmodex.flags.MODE.OPENMEMORY,
    exinfo=pyfmodex.structure_declarations.CREATESOUNDEXINFO(length=len(raw)))
assert sound.num_subsounds==expected==65
records=[]
try:
    for index in range(sound.num_subsounds):
        sub=sound.get_subsound(index)
        try:
            original=sub.name
            if isinstance(original,bytes):original=original.decode('utf8')
            name=re.sub(r'[^A-Za-z0-9_.-]','_',Path(original).stem)
            assert name and not (out/(name+'.wav')).exists() or (out/(name+'.wav')).is_file()
            data=subsound_to_wav(sub)
            with wave.open(io.BytesIO(data),'rb') as wav:
                width,channels,rate,frames=wav.getsampwidth(),wav.getnchannels(),wav.getframerate(),wav.getnframes()
                pcm=wav.readframes(frames)
                assert width==2 and channels in [1,2] and len(pcm)==frames*channels*width
                values=np.frombuffer(pcm,dtype='<i2').astype(float)/32768
                assert len(values) and np.isfinite(values).all()
                rms=float(np.sqrt(np.mean(values**2)));peak=float(np.max(np.abs(values)))
                assert rms>0 and frames/rate>.05
            (out/(name+'.wav')).write_bytes(data)
            records.append({'index':index,'sourceName':original,'file':name+'.wav','sampleRate':rate,
                'channels':channels,'sampleFrames':frames,'seconds':frames/rate,'rms':rms,'peak':peak,
                'sha256':hashlib.sha256(data).hexdigest()})
        finally:sub.release()
finally:
    sound.release();system.release()
assert len({r['file'] for r in records})==65
manifest={'donor':'Stronghold Crusader 2 English Ranger','source':'en.v/sound/en/milspeech_ranger_def.fsb',
          'sourceSha256':hashlib.sha256(raw).hexdigest(),'sourceFormat':'FSB5 Vorbis',
          'decoder':'fmod_toolkit/pyfmodex, explicit NOSOUND output, no playback',
          'sampleCount':65,'samples':records}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps({'count':len(records),'duration':sum(r['seconds'] for r in records),
                  'files':[r['file'] for r in records]},indent=2))
