"""Run existing Vision mesh/rig parser on staged Knight donor models.

Requires inventory-knight-donors.py then stage-knight-donors.py. All decoded
geometry stays in ignored output/knight-donor-audit; no render or game launch.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "vendor/zhufile-release/io_scene_烛龙数据/文件"))
from read_ranger_animations import read_animation
from bpformat import bpnumpy
from projectanarchy.anarchyfile import anarchyfile
from projectanarchy.anarchymodel import modelclasses

OUT = ROOT / "output/knight-donor-audit"
PROBES = {
    "SHC2": (("rider", "meshes/characters/knight_templar/knight_templar.high.model", "hero"),
             ("horse", "meshes/characters/knight_horse/knight_horse.high.model", "horse"),
             ("mace", "meshes/props/weapons/knight_templar_mace.high.model", None)),
    "SH3": (("rider", "meshes/characters/knight/knight.high.model", "hero"),
            ("horse", "meshes/characters/knight_horse/knight_horse.high.model", "horse"),
            ("sword", "meshes/props/weapons/sword.high.MODEL", None),
            ("shield", "meshes/props/weapons/shield.high.MODEL", None)),
}


def material_segments(path: Path, total_faces: int):
    bp = bpnumpy.类().filepath(str(path))
    try:
        model = anarchyfile(bp, {"MBUS": modelclasses["MBUS"]})
        records = model.MBUS.顶点划分信息列表
    finally:
        bp.close()
    segments = []
    next_face = 0
    for loop_start, loop_count, _vert_start, _vert_count, material_index in records:
        if int(loop_start) % 3 or int(loop_count) % 3 or int(loop_start) // 3 != next_face:
            raise ValueError(f"Invalid/noncontiguous submesh face range: {path}")
        count = int(loop_count) // 3
        segments.append({"firstFace": next_face, "faceCount": count,
                         "materialIndex": int(material_index)})
        next_face += count
    if next_face != total_faces:
        raise ValueError(f"Submesh faces do not cover mesh: {path}")
    return segments


def main():
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    report = {"scope": "Static Vision parser smoke; not visual or animation QA", "models": []}
    for game, probes in PROBES.items():
        item = manifest["games"][game]
        hashes = {r["path"].lower(): r["sha256"] for r in item["modelFiles"]}
        banks = {}
        for kind, meta in item["animationBanks"].items():
            path = OUT / "local-source" / game / meta["asset"]["path"]
            prefix = "hero.knight" if kind == "hero" else "animal.horse"
            banks[kind] = read_animation(path, prefix=prefix)
        for label, member, bank in probes:
            source = OUT / "local-source" / game / member
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest != hashes[member.lower()]:
                raise ValueError(f"Changed staged model: {source}")
            target = OUT / f"{game.lower()}-{label}-model.json"
            process = subprocess.run(
                [sys.executable, str(ROOT / "read_ranger_model.py"),
                 str(source), str(target)], capture_output=True, text=True,
                check=True)
            stats = json.loads(process.stdout)
            model = json.loads(target.read_text(encoding="utf-8"))
            segments = material_segments(source, stats["triangles"])
            names = {bone[0] for bone in model["bones"]}
            missing = []
            if bank:
                animated = {bone[0] for bone in banks[bank]["bones"]}
                missing = sorted(names - animated)
            report["models"].append({"game": game, "label": label,
                                     "member": member, "sourceSha256": digest,
                                     "geometry": stats,
                                     "materialSegments": segments,
                                     "animationBank": bank,
                                     "missingModelBonesInAnimationBank": missing})
            print(f"{game} {label}: {stats['vertices']} vertices, "
                  f"{stats['bones']} bones; missing animation bones {missing}")
    (OUT / "geometry-smoke.json").write_text(json.dumps(report, indent=2),
                                                encoding="utf-8")
    print(OUT / "geometry-smoke.json")


if __name__ == "__main__":
    main()
