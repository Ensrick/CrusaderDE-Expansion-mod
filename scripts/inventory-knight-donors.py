"""Inventory installed SC2/SH3 Knight sources without exporting donor binaries.

Writes only paths, hashes, model/actor bindings, and decoded animation metadata
to ignored output/knight-donor-audit/manifest.json. Does not launch a game.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from read_ranger_animations import read_animation

STEAM = Path(r"C:/Program Files (x86)/Steam/steamapps/common")
OUT = ROOT / "output/knight-donor-audit/manifest.json"


class XorArchive(io.BufferedIOBase):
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


class MemoryPath:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self.data = data

    def read_bytes(self):
        return self.data


def file_record(source: str, path: str, data: bytes):
    return {"container": source, "path": path, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def selected_entry(archive: zipfile.ZipFile, lookup: dict[str, str], source: str, path: str):
    actual = lookup.get(path.lower())
    if actual is None:
        raise FileNotFoundError(f"{source}!{path}")
    return file_record(source, actual, archive.read(actual))


def knight_anim_group(archive: zipfile.ZipFile, name: str):
    root = ET.fromstring(archive.read("definitions/animations.xml"))
    group = next(g for g in root if g.get("name") == name)
    return [{"name": a.get("name"), "sequence": a.get("sequence"),
             "file": a.get("file"),
             "events": [dict(e.attrib) for e in a.findall("event")]}
            for a in group.iter("animation")]


def definition(archive: zipfile.ZipFile, xml_path: str, name: str):
    root = ET.fromstring(archive.read(xml_path))
    node = next(n for n in root if n.get("name") == name)
    return {"name": name, "attributes": dict(node.attrib),
            "elements": [{"tag": child.tag, "attributes": dict(child.attrib)}
                         for child in node]}


def clip_summaries(archive: zipfile.ZipFile, source: str, archive_path: str,
                   prefixes: tuple[str, ...]):
    data = archive.read(archive_path)
    result = {"asset": file_record(source, archive_path, data),
              "groups": []}
    for prefix in prefixes:
        parsed = read_animation(MemoryPath(archive_path, data), prefix=prefix)
        result["groups"].append({"prefix": prefix,
                                 "skeletonBones": len(parsed["bones"]),
                                 "clips": [{"name": name,
                                            "keys": len(clip["positions"]),
                                            "seconds": round(clip["duration"], 4)}
                                           for name, clip in sorted(parsed["clips"].items())]})
    return result


def material_texture_paths(archive: zipfile.ZipFile, material_files: list[dict]):
    paths = set()
    for material in material_files:
        xml = ET.fromstring(archive.read(material["path"]))
        for node in xml.iter():
            for key in ("diffuse", "normalmap", "specularmap"):
                raw = node.get(key)
                if not raw:
                    continue
                normalized = raw.replace("\\", "/")
                at = normalized.lower().find("textures/")
                if at >= 0:
                    paths.add(normalized[at:].lower())
    return paths


def archive_inventory(game: str, archive_path: Path, model_names: tuple[str, ...],
                      model_paths: tuple[str, ...], weapon_paths: tuple[str, ...],
                      texture_archive: Path | None):
    with XorArchive(archive_path) as stream, zipfile.ZipFile(stream) as archive:
        lookup = {name.lower(): name for name in archive.namelist()}
        source = str(archive_path)
        selected = model_paths + weapon_paths
        model_files = [selected_entry(archive, lookup, source, path) for path in selected]
        material_files = [selected_entry(archive, lookup, source, path + "_data/materials.xml")
                          for path in selected]
        texture_refs = material_texture_paths(archive, material_files)
        model_definitions = [definition(archive, "definitions/models.xml", name)
                             for name in model_names]
        actors = [definition(archive, "definitions/actors.xml", "Knight")]
        knight_group = knight_anim_group(archive, "Knight")
        horse_group = knight_anim_group(archive, "Horse")
        hero_bank = clip_summaries(archive, source, "animations/characters/hero_master.anim",
                                   ("hero.knight", "hero.generic", "hero.lord"))
        horse_bank = clip_summaries(archive, source, "animations/characters/animal.horse_master.anim",
                                    ("animal.horse",))
        sound_defs = archive.read("scripts/sound_defs.lua").decode("utf-8-sig")
        voice_events = re.findall(
            r"_G\.Sound\.Milspeech\.Knight\.([A-Z_0-9]+)\s*=\s*\{(\d+),\s*(\d+)\}",
            sound_defs)
        result = {"archive": source,
                  "modelFiles": model_files,
                  "materialFiles": material_files,
                  "modelDefinitions": model_definitions,
                  "actorDefinitions": actors,
                  "animationGroups": {"Knight": knight_group, "Horse": horse_group},
                  "animationBanks": {"hero": hero_bank, "horse": horse_bank},
                  "voiceEventIds": [{"name": n, "bank": int(b), "id": int(i)}
                                    for n, b, i in voice_events]}
        if game == "SH3":
            script_path = "scripts/actors/military/knight.lua"
            result["knightLua"] = selected_entry(archive, lookup, source, script_path)
        if texture_archive is None:
            missing = texture_refs - set(lookup)
            if missing:
                raise FileNotFoundError(f"Missing {game} material textures: {sorted(missing)}")
            texture_names = [name for name in archive.namelist()
                             if (name.lower().startswith("textures/characters/knight/") or
                                 name.lower().startswith("textures/characters/knight_horse/") or
                                 name.lower() in texture_refs)
                             and name.lower().endswith(".dds")]
            result["textures"] = [selected_entry(archive, lookup, source, name)
                                  for name in sorted(texture_names)]
        else:
            with zipfile.ZipFile(texture_archive) as textures:
                texture_lookup = {name.lower(): name for name in textures.namelist()}
                missing = texture_refs - set(texture_lookup)
                if missing:
                    raise FileNotFoundError(f"Missing {game} material textures: {sorted(missing)}")
                texture_names = [name for name in textures.namelist()
                                 if (name.lower().startswith("textures/characters/knight_templar/") or
                                     name.lower().startswith("textures/characters/knight_horse/") or
                                     name.lower() in texture_refs)
                                 and name.lower().endswith(".dds")]
                result["textures"] = [file_record(str(texture_archive), name,
                                                    textures.read(name))
                                      for name in sorted(texture_names)]
        return result


def main():
    sc2root = STEAM / "Stronghold Crusader 2/assets"
    sh3root = STEAM / "Stronghold3/assets"
    sc2 = archive_inventory(
        "SHC2", sc2root / "assets.v",
        ("TEMPLAR_KNIGHT", "KNIGHT_HORSE", "KNIGHT_TEMPLAR_MACE"),
        ("meshes/characters/knight_templar/knight_templar.high.model",
         "meshes/characters/knight_horse/knight_horse.high.model"),
        ("meshes/props/weapons/knight_templar_mace.high.model",),
        sc2root / "textures.ultrahigh.pak")
    with XorArchive(sc2root / "en.v") as stream, zipfile.ZipFile(stream) as archive:
        voice = "sound/en/milspeech_knight_def.fsb"
        sc2["voiceBank"] = file_record(str(sc2root / "en.v"), voice, archive.read(voice))
    sh3 = archive_inventory(
        "SH3", sh3root / "core.v",
        ("KNIGHT", "KNIGHT_HORSE", "SWORD", "SHIELD"),
        ("meshes/characters/knight/knight.high.model",
         "meshes/characters/knight_horse/knight_horse.high.model"),
        ("meshes/props/weapons/sword.high.model",
         "meshes/props/weapons/shield.high.model"), None)
    voice = sh3root / "sound/en/milspeech_knight.fsb"
    sh3["voiceBank"] = file_record(str(voice), str(voice), voice.read_bytes())
    result = {"scope": "Read-only inventory; no extracted donor binaries or rendered art",
              "games": {"SHC2": sc2, "SH3": sh3}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for game, entry in result["games"].items():
        print(f"{game}: {len(entry['modelFiles'])} models/props, "
              f"{len(entry['textures'])} textures, "
              f"{len(entry['animationGroups']['Knight'])} Knight animation routes, "
              f"{len(entry['voiceEventIds'])} voice event IDs")
    print(OUT)


if __name__ == "__main__":
    main()
