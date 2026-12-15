"""Preflight SC2 Templar / SH3 Champion motion proof from staged originals.

No Blender, game, installation or output art is touched. The resulting JSON is a
small reproducible schedule for the guarded pose-strip renderer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from read_ranger_animations import read_animation

AUDIT = ROOT / "output/knight-donor-audit"
SOURCE = AUDIT / "local-source"
ROUTES = {
    "SHC2": {
        "footAttack": ("FRONT_01", "hero.lord.attack_front_01"),
        "mountedAttack": ("HORSE_STAND_1", "hero.knight.horseback_stand_attack_01"),
        "mount": ("MOUNT_HORSE", "hero.knight.mount_horse"),
        "dismount": ("DISMOUNT_HORSE", "hero.knight.mount_horse"),
    },
    "SH3": {
        "footAttack": ("HACK", "hero.knight.attack_hack"),
        "mountedAttack": ("HORSE_STAND_1", "hero.knight.horseback_stand_attack"),
        "mount": ("MOUNT_HORSE", "hero.knight.mount_horse"),
        "dismount": ("DISMOUNT_HORSE", "hero.knight.mount_horse"),
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def route(group: list[dict], label: str, clip: str) -> dict:
    matches = [item for item in group if item["name"] == label and item["sequence"] == clip]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one donor route {label} -> {clip}; found {len(matches)}")
    return matches[0]


def attack_moment(events: list[dict], duration: float) -> tuple[float, str]:
    hits = [float(e["frame_time"]) for e in events if e.get("name") == "OnHitFX"]
    if hits:
        chosen = hits[0]
        source = "OnHitFX"
    else:
        swishes = [float(e["frame_time"]) for e in events
                   if "swish" in e.get("id", "")]
        if not swishes:
            raise ValueError("Attack route has no OnHitFX or swish event to anchor preview")
        chosen = swishes[0]
        source = "swish cue (visual proxy; not a proved damage frame)"
    if chosen <= 0 or chosen >= duration:
        raise ValueError(f"Attack cue outside clip duration: {chosen} / {duration}")
    return chosen, source


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source_manifest = AUDIT / "manifest.json"
    source_geometry = AUDIT / "geometry-smoke.json"
    if not source_manifest.is_file() or not source_geometry.is_file():
        parser.error("Run inventory-knight-donors.py, stage-knight-donors.py and probe-knight-models.py first")
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    result = {
        "scope": "Original-donor, low-sample motion proof; no DE atlas or runtime mapping",
        "sourceManifestSha256": sha256(source_manifest),
        "geometrySmokeSha256": sha256(source_geometry),
        "games": {},
    }
    for game, requested in ROUTES.items():
        meta = manifest["games"][game]
        paths = {}
        for bank in ("hero", "horse"):
            asset = meta["animationBanks"][bank]["asset"]
            path = SOURCE / game / asset["path"]
            actual = sha256(path)
            if actual != asset["sha256"]:
                raise ValueError(f"Changed staged {game} {bank} animation bank: {path}")
            paths[bank] = {"path": str(path.relative_to(ROOT)), "sha256": actual}
        clips = read_animation(SOURCE / game / meta["animationBanks"]["hero"]["asset"]["path"],
                               prefix="hero.")["clips"]
        group = meta["animationGroups"]["Knight"]
        actions = {}
        for action, (label, name) in requested.items():
            donor_route = route(group, label, name)
            if name not in clips:
                raise ValueError(f"Routed donor clip missing from {game} bank: {name}")
            clip = clips[name]
            duration = clip["duration"]
            if action in ("footAttack", "mountedAttack"):
                moment, basis = attack_moment(donor_route["events"], duration)
                times = [max(0, moment - 0.20), moment, min(duration, moment + 0.25)]
            else:
                basis = "Five evenly spaced native mount keys; dismount reverses this clip"
                times = [duration * i / 4 for i in range(5)]
                if action == "dismount":
                    times.reverse()
            actions[action] = {
                "route": label,
                "clip": name,
                "durationSeconds": round(duration, 6),
                "keys": len(clip["positions"]),
                "nativeEvents": donor_route["events"],
                "sampleBasis": basis,
                "sampleSeconds": [round(t, 6) for t in times],
            }
        if actions["mount"]["clip"] != actions["dismount"]["clip"]:
            raise ValueError(f"{game} mount and dismount use different clips")
        result["games"][game] = {"animationBanks": paths, "actions": actions}
        print(f"{game}: native foot/mounted attacks and mount/reverse clip verified")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
