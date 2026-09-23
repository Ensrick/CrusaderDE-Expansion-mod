"""Pack the Ranger voice clips into one encrypted container (ASSET-01).

The mod needs the donor voice lines to work, but shipping 65 loose `Ranger_*.wav` files means
shipping 65 byte-identical copies of Firefly's originals, sitting in a folder, ready to be
copied out. Of everything in the package that is the one artefact with no argument behind it:
the sprites are at least re-rendered from a model, a wav is the original.

This writes `RangerVoices.dat` instead: one file, each clip under its own keystream, with the PCM
stored as raw samples rather than as a playable format. `runtime/RangerVoicePack.cs` decrypts a single clip in
memory when it is about to play and builds a Unity AudioClip directly, so **no audio file is ever
written to disk** - not at install, not at runtime.

**This is obfuscation, not security, and the code says so where a reader will see it.** The key
ships in the DLL and the decoded samples exist in memory while a line plays, so anyone determined
can still recover the audio. What it changes is that the distributed package contains no playable
audio file, and casual copying stops being a drag-and-drop.

It is also the audio half of the eventual generator: point `extract_ranger_audio.py` at the
player's own Stronghold Crusader 2 install, run this, and the mod ships no Firefly audio at all.

  py -3.13 scripts/build-voice-pack.py [--input output/ranger-audio] [--out output/ranger-audio/RangerVoices.dat]

UNIT-05d reuses the same container for the Stronghold 2 Hobilar (light cavalry) bank:

  py -3.13 scripts/build-voice-pack.py --input output/hobilar-audio --glob "Cavalry_*.wav"       --expect 52 --out output/hobilar-audio/HobilarVoices.dat

Container format, little-endian throughout:
  magic   "RNGRVOX1"                        8 bytes
  count   uint32                            number of clips
  then, per clip:
    nameLength  uint16, name  UTF-8 bytes
    sampleRate  uint32
    channels    uint16
    sampleCount uint32      (per channel)
    nonce       16 bytes
    payloadLen  uint32, payload bytes        keystream-XOR over little-endian int16 PCM

The keystream is SHA-256(key || nonce || counter) in 32-byte blocks, XORed with the PCM. That is
a real construction and it needs nothing outside the standard library on either side - .NET has
SHA256 built in, Python has hashlib - which matters because pulling a crypto dependency in to do
obfuscation would be the wrong trade.
"""
from pathlib import Path
import argparse, hashlib, io, json, os, struct, sys, wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get('UNITYPY_DEPS') or str(ROOT / '.deps'))

MAGIC = b'RNGRVOX1'
# Obfuscation key, not a secret. The same constant ships in the DLL; see the module docstring.
KEY_MATERIAL = b'CrusaderDE-Expansion-mod/RangerVoices/v1'


def keystream_xor(data, nonce):
    """XOR `data` with SHA-256(key || nonce || counter) blocks. Mirrored in RangerVoicePack.cs."""
    key = hashlib.sha256(KEY_MATERIAL).digest()
    out = bytearray(data)
    for offset in range(0, len(out), 32):
        block = hashlib.sha256(key + nonce + (offset // 32).to_bytes(4, 'little')).digest()
        chunk = out[offset:offset + 32]
        for i in range(len(chunk)):
            chunk[i] ^= block[i]
        out[offset:offset + 32] = chunk
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--input', type=Path, default=ROOT / 'output/ranger-audio')
    ap.add_argument('--out', type=Path, default=ROOT / 'output/ranger-audio/RangerVoices.dat')
    ap.add_argument('--expect', type=int, default=65, help='clip count the runtime asserts')
    ap.add_argument('--glob', default='Ranger_*.wav', help='clip filename pattern (Hobilar: Cavalry_*.wav)')
    args = ap.parse_args()

    sources = sorted(p for p in args.input.glob(args.glob))
    if len(sources) != args.expect:
        raise SystemExit(f'expected {args.expect} {args.glob} in {args.input}, found {len(sources)}')

    body, manifest = io.BytesIO(), []
    for path in sources:
        with wave.open(str(path), 'rb') as wav:
            channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
            frames = wav.getnframes()
            pcm = wav.readframes(frames)
        if width != 2:
            raise SystemExit(f'{path.name}: expected 16-bit PCM, got {width * 8}-bit')
        if channels not in (1, 2):
            raise SystemExit(f'{path.name}: expected mono or stereo, got {channels}')
        if len(pcm) != frames * channels * width:
            raise SystemExit(f'{path.name}: truncated PCM')
        nonce = os.urandom(16)
        payload = keystream_xor(pcm, nonce)
        name = path.name.encode('utf8')
        body.write(struct.pack('<H', len(name)) + name)
        body.write(struct.pack('<IHI', rate, channels, frames))
        body.write(nonce)
        body.write(struct.pack('<I', len(payload)) + payload)
        manifest.append(dict(name=path.name, sampleRate=rate, channels=channels, samples=frames,
                             seconds=round(frames / rate, 3),
                             sourceSHA256=hashlib.sha256(path.read_bytes()).hexdigest()))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(MAGIC + struct.pack('<I', len(sources)) + body.getvalue())
    report = args.out.with_suffix('.json')
    report.write_text(json.dumps(dict(
        container=args.out.name, clips=len(sources),
        containerSHA256=hashlib.sha256(args.out.read_bytes()).hexdigest(),
        totalSeconds=round(sum(c['seconds'] for c in manifest), 2),
        note=('Obfuscation, not security: the key is derived from a constant that also ships in '
              'the DLL. The point is that the distributed package contains no playable audio '
              'file and none is ever written to disk at runtime.'),
        entries=manifest), indent=2), encoding='utf8')
    total = sum(c['seconds'] for c in manifest)
    print(f'{len(sources)} clips, {total:.1f}s -> {args.out} ({args.out.stat().st_size / 1048576:.2f} MB)')
    print('manifest', report)
    print('NOTE: the loose .wav sources stay local and untracked; only the container installs.')


if __name__ == '__main__':
    main()
