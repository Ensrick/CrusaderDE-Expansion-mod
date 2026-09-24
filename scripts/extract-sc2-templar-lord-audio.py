"""Stage SC2 Templar lord speech silently from the owner's installed game.

    py -3.13 scripts/extract-sc2-templar-lord-audio.py

The 43 source WAVs and manifest are written under ignored output/. This never
opens an audio output or the game. The mapping is a proposed editorial
crosswalk, not a ready-to-install DE CustomMedia pack: unmatched and merely
similar lines require review, and no donor media belongs in Git.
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
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
from fmod_toolkit.fmod import pyfmodex, subsound_to_wav  # noqa: E402

DEFAULT_SHC2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2")
DEFAULT_DE = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition")
BANK_ENTRY = "sound/en/speech_overlord_def.fsb"
CAPTIONS_ENTRY = "interface/i18n/en.xml"
ROLE_DOC = Path("Stronghold Crusader Definitive Edition_Data/StreamingAssets/CustomMediaExample/ReadMe.txt")

# Each candidate is source event, confidence. "direct" means the SC2 caption
# supports the DE action; it does not certify that the recorded line has been
# listened to. "approximate" needs editorial approval. None means no defensible
# match in the donor. The DE example has 32 filenames despite saying "30".
ROLE_CANDIDATES: dict[str, tuple[str | None, str]] = {
    "about2siege": ("te_siege_01", "direct"),
    "add_player": ("te_add_player", "direct"),
    "ally_need_help": ("te_need_help_01", "direct"),
    "angry_castle_damaged": (None, "gap"),
    "angry_siege_lost": ("te_anger_01", "approximate"),
    "boast_of_kill": ("te_boast_01", "approximate"),
    "cant_attack": ("te_noattack_01", "approximate"),
    "cant_help": ("te_nohelp_01", "approximate"),
    "congrats_on_kill": ("te_congrats_01", "direct"),
    "defeat": ("te_defeat_01", "direct"),
    "die_ally": ("te_ally_death_01", "direct"),
    "kick_player": ("te_kick_player", "direct"),
    "kill_npc": ("te_vict_04", "approximate"),
    "kill_player": ("te_vict_02", "approximate"),
    "nerv_pre_siege": (None, "gap"),
    "nerv_weak": ("te_weak_01", "direct"),
    "not_sending_goods": ("te_notsent_01", "direct"),
    "request_goods": ("te_req_01", "direct"),
    "sent_goods": ("te_sent_01", "direct"),
    "taunt1": ("te_taunt_01", "direct"),
    "taunt2": ("te_taunt_02", "direct"),
    "taunt3": ("te_taunt_03", "direct"),
    "taunt4": ("te_taunt_04", "direct"),
    "team_losing": ("te_team_losing_01", "direct"),
    "team_winning": ("te_team_winning_01", "direct"),
    "thank_goods": ("te_thanks_01", "direct"),
    "victory_good": ("te_vict_03", "approximate"),
    "victory_harass": (None, "gap"),
    "will_attack_enemy": ("te_willattack_01", "direct"),
    "will_send_troops": ("te_helpsent_01", "direct"),
    "wont_attack": ("te_noattack_02", "approximate"),
    "wont_help": ("te_nohelp_02", "approximate"),
}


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


def read_archive_entries(path: Path) -> tuple[bytes, bytes]:
    with XorArchive(path) as stream, zipfile.ZipFile(stream) as archive:
        return archive.read(BANK_ENTRY), archive.read(CAPTIONS_ENTRY)


def read_events(path: Path, fev_path: Path) -> dict[str, int]:
    text = path.read_text(encoding="latin-1")
    pairs = re.findall(
        r"(?m)^Name\s+: /overlord/(te_[a-z0-9_]+)\s*\r?\n"
        r"Index[^\n]*\r?\nId\s+: EVENTID_SPEECH_OVERLORD_TE_[A-Z0-9_]+ = (\d+)",
        text,
    )
    events = {name: int(number) for name, number in pairs}
    fev = fev_path.read_bytes()
    fev_names = set(re.findall(rb"\.\./wavs/speech/overlord/en/(te_[a-z0-9_]+)\.wav", fev))
    fev_names = {name.decode("ascii") for name in fev_names}
    if len(pairs) != 43 or len(events) != 43 or events.keys() != fev_names:
        raise ValueError("Templar speech event list differs between speech.txt and speech.fev")
    return events


def read_captions(data: bytes) -> dict[str, str]:
    root = ET.fromstring(data)
    namespace = {"s": "urn:schemas-microsoft-com:office:spreadsheet"}
    captions = {}
    for row in root.findall(".//s:Row", namespace):
        cells = []
        for cell in row.findall("s:Cell", namespace):
            value = cell.find("s:Data", namespace)
            cells.append(value.text or "" if value is not None else "")
        if cells and cells[0].startswith("OVERLORD_TE_"):
            captions["te_" + cells[0][12:].lower()] = cells[2] if len(cells) > 2 else ""
    if len(captions) != 43 or any(not value for value in captions.values()):
        raise ValueError("Expected 43 translated Templar speech captions")
    return captions


def wav_stats(data: bytes) -> dict:
    with wave.open(io.BytesIO(data), "rb") as wav:
        channels, width, rate, frames = (
            wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()
        )
        pcm = wav.readframes(frames)
    if channels not in (1, 2) or width != 2 or rate <= 0 or frames <= 0:
        raise ValueError("Unsupported decoded audio format")
    if len(pcm) != frames * channels * width or not any(pcm):
        raise ValueError("Empty or truncated decoded Templar audio")
    return dict(sampleRate=rate, channels=channels, sampleFrames=frames,
                seconds=round(frames / rate, 4))


def role_manifest(readme: Path, text_example: Path, events: dict[str, int]) -> list[dict]:
    text = readme.read_text(encoding="utf-8-sig")
    roles = re.findall(r"(?m)^([a-z0-9_]+)\.wav - ", text)
    if len(roles) != 32 or len(set(roles)) != 32 or set(roles) != ROLE_CANDIDATES.keys():
        raise ValueError("DE CustomMediaExample role list has changed; review crosswalk")
    text_keys = set(re.findall(r"(?m)^([A-Z0-9_]+)\s*=", text_example.read_text(encoding="utf-8-sig")))
    dialogue_keys = {role.upper() for role in roles if role not in {"add_player", "kick_player"}}
    nickname_keys = {f"NICKNAME{index}" for index in range(1, 9)}
    if text_keys != dialogue_keys | nickname_keys:
        raise ValueError("DE text.txt keys differ from 30 dialogue roles plus eight nicknames")
    result = []
    for role in roles:
        source, confidence = ROLE_CANDIDATES[role]
        if source is not None and source not in events:
            raise ValueError(f"No source Templar event for {role}: {source}")
        result.append(dict(deRole=role + ".wav", sc2Event=source,
                           stagedFile=source + ".wav" if source else None,
                           status=confidence))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shc2", type=Path, default=DEFAULT_SHC2)
    ap.add_argument("--de", type=Path, default=DEFAULT_DE)
    ap.add_argument("--out", type=Path, default=ROOT / "output/sc2-templar-lord-audio")
    args = ap.parse_args()

    table_path = args.shc2 / "assets/sound/speech.txt"
    fev_path = args.shc2 / "assets/sound/speech.fev"
    events = read_events(table_path, fev_path)
    bank, locale = read_archive_entries(args.shc2 / "assets/en.v")
    if bank[:4] != b"FSB5":
        raise ValueError("Expected FSB5 overlord bank")
    captions = read_captions(locale)
    if events.keys() != captions.keys():
        raise ValueError("Templar events and English caption keys differ")
    roles = role_manifest(args.de / ROLE_DOC,
                          args.de / ROLE_DOC.parent / "text.txt", events)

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
            if sound.num_subsounds != struct.unpack_from("<I", bank, 8)[0]:
                raise ValueError("FSB sample count does not match FMOD decoder")
            args.out.mkdir(parents=True, exist_ok=True)
            for index in range(sound.num_subsounds):
                sub = sound.get_subsound(index)
                try:
                    name = sub.name
                    if isinstance(name, bytes):
                        name = name.decode("ascii")
                    if name not in events:
                        continue
                    data = subsound_to_wav(sub)
                    audio = wav_stats(data)
                    target = args.out / (name + ".wav")
                    target.write_bytes(data)
                    if hashlib.sha256(target.read_bytes()).digest() != hashlib.sha256(data).digest():
                        raise ValueError(f"Written clip does not verify: {target.name}")
                    records.append(dict(index=index, event=name, eventId=events[name],
                                        caption=captions[name], file=target.name,
                                        sha256=hashlib.sha256(data).hexdigest(), **audio))
                finally:
                    sub.release()
        finally:
            sound.release()
    finally:
        system.release()

    if len(records) != 43 or {record["event"] for record in records} != events.keys():
        raise ValueError("Decoded Templar sample set is incomplete or duplicated")
    records.sort(key=lambda record: record["eventId"])
    manifest = dict(donor="Stronghold Crusader 2 English Templar overlord speech",
                    source=f"en.v/{BANK_ENTRY}", sourceSha256=hashlib.sha256(bank).hexdigest(),
                    eventTable="assets/sound/speech.txt",
                    eventTableSha256=hashlib.sha256(table_path.read_bytes()).hexdigest(),
                    fevIndex="assets/sound/speech.fev",
                    fevIndexSha256=hashlib.sha256(fev_path.read_bytes()).hexdigest(),
                    captionSource=f"en.v/{CAPTIONS_ENTRY}",
                    captionSourceSha256=hashlib.sha256(locale).hexdigest(),
                    deRoleSource=str(ROLE_DOC).replace("\\", "/"),
                    deRoleSourceSha256=hashlib.sha256((args.de / ROLE_DOC).read_bytes()).hexdigest(),
                    decoder="fmod_toolkit/pyfmodex with explicit NOSOUND; no playback",
                    roleCount=len(roles), deDialogueTextRoles=30,
                    deNicknameTextKeys=8, roles=roles,
                    eventCount=len(events), samples=records)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = {status: sum(role["status"] == status for role in roles)
              for status in ("direct", "approximate", "gap")}
    print(json.dumps(dict(events=len(events), clips=len(records),
                          seconds=round(sum(record["seconds"] for record in records), 2),
                          deRoles=len(roles), mapping=counts, out=str(args.out)), indent=2))


if __name__ == "__main__":
    main()
