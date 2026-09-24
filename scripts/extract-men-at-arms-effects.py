"""Stage SC2 sword draw/sheath effects for the Men-at-Arms, without playback.

The seven named samples belong to FMOD events `sfx/mil/armor_misc/swordpull`
and `swordreplace` (IDs 581 and 582 in installed SC2 assets/sound/sfx.txt).
They are optional candidates for Claude's eventual runtime effect route; no
game or plugin files are changed here.

    py -3.13 scripts/extract-men-at-arms-effects.py [--shc2 PATH] [--out PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
from fmod_toolkit.fmod import pyfmodex, subsound_to_wav  # noqa: E402

speech_spec = importlib.util.spec_from_file_location(
    "extract_maa_speech", ROOT / "scripts/extract-men-at-arms-audio.py"
)
speech = importlib.util.module_from_spec(speech_spec)
speech_spec.loader.exec_module(speech)
DEFAULT_SHC2 = speech.DEFAULT_SHC2
SELECTED = {**{f"sword_pull_{i:02d}": "draw" for i in range(1, 5)},
            **{f"sword_replace_{i:02d}": "sheathe" for i in range(1, 4)}}
EVENT_IDS = {"draw": 581, "sheathe": 582}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shc2", type=Path, default=DEFAULT_SHC2)
    ap.add_argument("--out", type=Path, default=ROOT / "output/men-at-arms-audio/effects")
    args = ap.parse_args()
    bank_path = args.shc2 / "assets/sound/sfx_military.fsb"
    event_path = args.shc2 / "assets/sound/sfx.txt"
    event_text = event_path.read_text(encoding="latin-1")
    for suffix, ident in (("swordpull", 581), ("swordreplace", 582)):
        line = f"EVENTID_SFX_MIL_ARMOR_MISC_{suffix.upper()} = {ident}"
        if line not in event_text:
            raise SystemExit(f"Missing expected SC2 SFX event: {line}")
    bank = bank_path.read_bytes()
    if bank[:4] != b"FSB5":
        raise SystemExit("Expected FSB5 SC2 military SFX bank")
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
            args.out.mkdir(parents=True, exist_ok=True)
            for index in range(sound.num_subsounds):
                sub = sound.get_subsound(index)
                try:
                    source_name = sub.name
                    if isinstance(source_name, bytes):
                        source_name = source_name.decode("utf-8")
                    if source_name not in SELECTED:
                        continue
                    event = SELECTED[source_name]
                    wav = subsound_to_wav(sub)
                    audio = speech.stats(wav)
                    name = "MaaSfx_" + source_name + ".wav"
                    (args.out / name).write_bytes(wav)
                    records.append(dict(index=index, sourceName=source_name,
                                        event=event, eventId=EVENT_IDS[event], file=name,
                                        sha256=hashlib.sha256(wav).hexdigest(), **audio))
                finally:
                    sub.release()
        finally:
            sound.release()
    finally:
        system.release()
    if {re.sub(r"^MaaSfx_|\.wav$", "", row["file"]) for row in records} != set(SELECTED):
        raise SystemExit("The installed SC2 bank lacks a required draw/sheath sample")
    manifest = dict(donor="Stronghold Crusader 2 military SFX: sword pull/replace",
                    source="assets/sound/sfx_military.fsb",
                    sourceSha256=hashlib.sha256(bank).hexdigest(),
                    sourceFormat="FSB5", eventTable="assets/sound/sfx.txt",
                    eventTableSha256=hashlib.sha256(event_path.read_bytes()).hexdigest(),
                    decoder="fmod_toolkit/pyfmodex, explicit NOSOUND output, no playback",
                    sampleCount=len(records), samples=records)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(dict(clips=len(records), seconds=round(sum(r["seconds"] for r in records), 2),
                          out=str(args.out)), indent=2))


if __name__ == "__main__":
    main()
