"""Silently stage SC2 Men-at-Arms speech from the owner's installed game.

SC2 assigns Manatarms to Sound.Milspeech.Spear in
scripts/sound/unit_speech_definitions.lua. The Spear recordings live in the
English en.v archive, not in a distinct Manatarms bank. This script decodes
the bank in FMOD NOSOUND mode and never opens an audio output or the game.

    py -3.13 scripts/extract-men-at-arms-audio.py [--shc2 PATH] [--out PATH]

The output is local, ignored donor material. Do not commit or distribute the
decoded WAV files. See ASSETS.md for the project's asset policy.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import struct
import sys
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
from fmod_toolkit.fmod import pyfmodex, subsound_to_wav  # noqa: E402

DEFAULT_SHC2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2")
BANK_ENTRY = "sound/en/milspeech_spear_def.fsb"
SPEECH_MAP_ENTRY = "scripts/sound/unit_speech_definitions.lua"
ASSIGNMENT = 'usp["Manatarms"] = Sound.Milspeech.Spear;'


class XorArchive(io.BufferedIOBase):
    """Random-access XOR-0x55 ZIP stream used by SC2's .v archives."""

    def __init__(self, path: Path):
        self.source = path.open("rb")
        self.table = bytes(i ^ 0x55 for i in range(256))

    def read(self, size=-1):
        return self.source.read(size).translate(self.table)

    def seek(self, offset, whence=0):
        return self.source.seek(offset, whence)

    def tell(self):
        return self.source.tell()

    def seekable(self):
        return True

    def readable(self):
        return True

    def close(self):
        self.source.close()
        super().close()


def read_archive_entry(path: Path, entry: str) -> bytes:
    with XorArchive(path) as stream, zipfile.ZipFile(stream) as archive:
        return archive.read(entry)


def speech_events(path: Path) -> dict[str, int]:
    text = path.read_text(encoding="latin-1")
    names = re.findall(r"^Name\s+: /spear/([a-z_]+)\s*$", text, re.MULTILINE)
    ids = re.findall(r"^Id\s+: EVENTID_MILSPEECH_SPEAR_([A-Z_]+) = (\d+)\s*$", text, re.MULTILINE)
    by_name = {name.upper(): int(number) for name, number in ids}
    if len(names) != len(ids) or {name.upper() for name in names} != set(by_name):
        raise ValueError("SC2 Spear speech event table is inconsistent")
    return by_name


def stats(data: bytes):
    with wave.open(io.BytesIO(data), "rb") as wav:
        channels, width, rate, frames = (
            wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()
        )
        pcm = wav.readframes(frames)
    if width != 2 or channels not in (1, 2) or rate <= 0 or frames / rate < 0.05:
        raise ValueError("Unsupported or empty decoded PCM clip")
    if len(pcm) != frames * channels * width:
        raise ValueError("Truncated decoded PCM clip")
    values = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    rms = (sum(value * value for value in values) / len(values)) ** 0.5 / 32768
    peak = max(abs(value) for value in values) / 32768
    if rms <= 0:
        raise ValueError("Decoded PCM clip is silent")
    return dict(sampleRate=rate, channels=channels, sampleFrames=frames,
                seconds=round(frames / rate, 4), rms=round(rms, 6), peak=round(peak, 6))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shc2", type=Path, default=DEFAULT_SHC2)
    ap.add_argument("--out", type=Path, default=ROOT / "output/men-at-arms-audio")
    args = ap.parse_args()

    speech_map = read_archive_entry(args.shc2 / "assets/assets.v", SPEECH_MAP_ENTRY).decode("utf-8-sig")
    if ASSIGNMENT not in speech_map:
        raise SystemExit("Installed SC2 no longer assigns Manatarms to Sound.Milspeech.Spear")
    event_table = args.shc2 / "assets/sound/milspeech.txt"
    events = speech_events(event_table)
    bank = read_archive_entry(args.shc2 / "assets/en.v", BANK_ENTRY)
    if bank[:4] != b"FSB5":
        raise SystemExit("Expected FSB5 Spear speech bank")
    header_count = struct.unpack_from("<I", bank, 8)[0]

    system = pyfmodex.System()
    system.output = pyfmodex.enums.OUTPUTTYPE.NOSOUND
    system.init(1, pyfmodex.flags.INIT_FLAGS.NORMAL, None)
    records = []
    try:
        sound = system.create_sound(
            bank, pyfmodex.flags.MODE.OPENMEMORY,
            exinfo=pyfmodex.structure_declarations.CREATESOUNDEXINFO(length=len(bank)),
        )
        try:
            if sound.num_subsounds != header_count:
                raise ValueError(f"FSB header says {header_count}, decoder reports {sound.num_subsounds}")
            args.out.mkdir(parents=True, exist_ok=True)
            for index in range(sound.num_subsounds):
                sub = sound.get_subsound(index)
                try:
                    original = sub.name
                    if isinstance(original, bytes):
                        original = original.decode("utf-8")
                    filename = Path(original).stem + ".wav"
                    if not re.fullmatch(r"Spear_[A-Za-z_]+[0-9]*\.wav", filename):
                        raise ValueError(f"Unexpected SC2 Spear clip: {original}")
                    key = re.sub(r"[0-9]+$", "", Path(filename).stem[6:]).upper()
                    if key not in events:
                        raise ValueError(f"No SC2 Spear event for {original}: {key}")
                    data = subsound_to_wav(sub)
                    audio = stats(data)
                    (args.out / filename).write_bytes(data)
                    records.append(dict(index=index, event=key, eventId=events[key],
                                        sourceName=original, file=filename,
                                        sha256=hashlib.sha256(data).hexdigest(), **audio))
                finally:
                    sub.release()
        finally:
            sound.release()
    finally:
        system.release()

    if len({record["file"].lower() for record in records}) != len(records):
        raise ValueError("Spear clip names collide")
    manifest = dict(donor="Stronghold Crusader 2 English Manatarms = Spear speech",
                    source=f"en.v/{BANK_ENTRY}", sourceSha256=hashlib.sha256(bank).hexdigest(),
                    sourceFormat="FSB5 Vorbis", sourceAssignment=f"assets.v/{SPEECH_MAP_ENTRY}: {ASSIGNMENT}",
                    eventTable="assets/sound/milspeech.txt",
                    eventTableSha256=hashlib.sha256(event_table.read_bytes()).hexdigest(),
                    decoder="fmod_toolkit/pyfmodex, explicit NOSOUND output, no playback",
                    eventCount=len(events), sampleCount=len(records), events=events, samples=records)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(dict(events=len(events), clips=len(records),
                          seconds=round(sum(record["seconds"] for record in records), 2),
                          out=str(args.out)), indent=2))


if __name__ == "__main__":
    main()
