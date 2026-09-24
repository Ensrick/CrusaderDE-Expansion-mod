"""Full-target validation for a rebake-v3/v4/v5 Hobilar pack (incl. v5 split attack variants).

Adds `fullTargetValidation` to the pack's validation.json (hash fields untouched) after checking:

1. Every one of the 2,080 native `body_knight-N[x]` names in atlas.json resolves: rect inside the
   atlas, valid pivot, PPU 82, its sourceKey is the exact-plan renderKey of that name (plus the
   `-B` suffix exactly for odd attack names 1296-1439 when splitAttackVariants is set).
2. Every unique source: decoded atlas colour/mask equal the finished PNGs, colour alpha == mask
   alpha, mask B == 0, raw metadata aliases == the names that point at it.
3. Attack sources (procedural): tip-to-line deviation <= 0.5% spear, shaft/line < 1 deg, roll 0,
   yaw < 3 deg, pennant-horse overlaps 0 (from each raw meta).
4. Non-attack sources: rider+horse projected shadow geometry identical to frozen v2 (raw meta
   flag), and every raw-render alpha difference against the v3 rebake (whose 800 non-attack
   sources were proven alpha/mask/pivot identical to the installed 0.8.32 carry atlas by its own
   pack gate) lies inside the shield zone = bounding box of the pixels whose team-mask R changed
   (old or new shield face), padded by SHIELD_PAD for the unmasked rim and boss. Raw renders
   are compared because the finished alpha also carries the compact shadow, which moves with
   the shield by design.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json"
INSTALLED = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-carry-upright-rear-v1"
SPEAR = 286.79254
SHIELD_PAD = 12
V3_RAW = ROOT / "output/sh2-hobilar/rebake-v3-full2/raw"
V3_PACK = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-rebake-v3-attack-light-v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def crop(atlas: Image.Image, frame: dict) -> Image.Image:
    r, h = frame["rect"], atlas.height
    return atlas.crop((r["x"], h - r["y"] - r["h"], r["x"] + r["w"], h - r["y"]))


def on_canvas(img: Image.Image, pivot: dict, size=(700, 700)) -> np.ndarray:
    """Place a sprite so its ground pivot lands at a fixed canvas point."""
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    x = round(350 - pivot["x"] * img.width)
    y = round(560 - (1 - pivot["y"]) * img.height)
    canvas.paste(img, (x, y))
    return np.asarray(canvas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", type=Path, required=True)
    ap.add_argument("--rebake", type=Path, required=True)
    opt = ap.parse_args()
    val_path = opt.pack / "validation.json"
    val = json.loads(val_path.read_text(encoding="utf-8"))
    for key, file in (("atlasSha256", "atlas.png"), ("maskSha256", "atlas_m.png"), ("atlasJsonSha256", "atlas.json")):
        assert sha(opt.pack / file) == val[key], f"{file} hash differs from validation.json"
    split = bool(val.get("splitAttackVariants"))
    atlas_json = json.loads((opt.pack / "atlas.json").read_text(encoding="utf-8"))
    frames = atlas_json["frames"]
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    plan_key = {r["sprite"]: r for r in plan["records"]}
    color = Image.open(opt.pack / "atlas.png").convert("RGBA")
    mask = Image.open(opt.pack / "atlas_m.png").convert("RGBA")
    errors, by_source = [], {}
    names = [f["name"] for f in frames]
    if len(names) != 2080 or len(set(names)) != 2080 or set(names) != set(plan_key):
        errors.append("native name set differs from the 2,080-slot plan")
    for f in frames:
        rec = plan_key[f["name"]]
        index = int(f["name"].split("-")[1].rstrip("x"))
        expected = rec["renderKey"] + ("-B" if split and rec["donorClip"] == "lc_stationary_attack"
                                        and index >= 1296 else "")
        if f["sourceKey"] != expected:
            errors.append(f"{f['name']}: sourceKey {f['sourceKey']} != {expected}")
        r = f["rect"]
        if not (r["x"] >= 0 and r["y"] >= 0 and r["x"] + r["w"] <= color.width and r["y"] + r["h"] <= color.height):
            errors.append(f"{f['name']}: rect outside atlas")
        if not (0 <= f["pivot"]["x"] <= 1 and 0 <= f["pivot"]["y"] <= 1) or f["pixelsPerUnit"] != 82.0:
            errors.append(f"{f['name']}: pivot/PPU invalid")
        by_source.setdefault(f["sourceKey"], []).append(f)
    inst_json = json.loads((INSTALLED / "atlas.json").read_text(encoding="utf-8"))
    inst_frames = {f["sourceKey"]: f for f in inst_json["frames"]}
    inst_color = Image.open(INSTALLED / "atlas.png").convert("RGBA")
    inst_mask = Image.open(INSTALLED / "atlas_m.png").convert("RGBA")
    attack_stats = {"frames": 0, "maxTipLineDeviation": 0.0, "maxShaftLineAngleDegrees": 0.0,
                    "maxRollChangeDegrees": 0.0, "maxYawDeviationDegrees": 0.0, "pennantHorseOverlapPairs": 0}
    shield = {"sources": 0, "alphaDiffPixels": 0, "alphaDiffOutsideShieldZone": 0, "worst": []}
    for key, group in sorted(by_source.items()):
        first = group[0]
        if any(g["rect"] != first["rect"] or g["pivot"] != first["pivot"] for g in group):
            errors.append(f"{key}: aliases disagree on rect/pivot")
        meta = json.loads((opt.rebake / "finished/meta" / f"{key}.json").read_text(encoding="utf-8"))
        raw = json.loads((opt.rebake / "raw/meta" / f"{key}.json").read_text(encoding="utf-8"))
        if sorted(raw["nativeAliases"]) != sorted(g["name"] for g in group):
            errors.append(f"{key}: raw aliases differ from atlas names")
        c = crop(color, first); m = crop(mask, first)
        fc = Image.open(opt.rebake / "finished" / meta["outputs"]["color"]["file"]).convert("RGBA")
        fm = Image.open(opt.rebake / "finished" / meta["outputs"]["mask"]["file"]).convert("RGBA")
        if c.tobytes() != fc.tobytes() or m.tobytes() != fm.tobytes():
            errors.append(f"{key}: decoded atlas pixels differ from finished source")
        ca, ma = np.asarray(c), np.asarray(m)
        if not np.array_equal(ca[:, :, 3], ma[:, :, 3]) or ma[:, :, 2].any():
            errors.append(f"{key}: colour/mask alpha or mask blue invalid")
        d = raw.get("detail", {})
        if key.startswith("lc_stationary_attack"):
            if d.get("procedural"):
                attack_stats["frames"] += 1
                for k in ("maxTipLineDeviation", "maxShaftLineAngleDegrees", "maxRollChangeDegrees",
                          "maxYawDeviationDegrees"):
                    src = {"maxTipLineDeviation": "tipLineDeviation", "maxShaftLineAngleDegrees": "shaftLineAngleDegrees",
                           "maxRollChangeDegrees": "rollChangeDegrees", "maxYawDeviationDegrees": "yawDeviationDegrees"}[k]
                    attack_stats[k] = max(attack_stats[k], d.get(src) or 0.0)
                attack_stats["pennantHorseOverlapPairs"] += d.get("pennantHorseOverlapPairs", 0)
            continue
        if not raw.get("riderHorseShadowIdenticalToFrozenV2"):
            errors.append(f"{key}: rider+horse geometry differs from frozen v2")
        a_old = np.asarray(Image.open(V3_RAW / "color" / f"{key}.png"))[:, :, 3]
        a_new = np.asarray(Image.open(opt.rebake / "raw/color" / f"{key}.png"))[:, :, 3]
        r_old = np.asarray(Image.open(V3_RAW / "mask" / f"{key}_m.png"))[:, :, 0] > 0
        r_new = np.asarray(Image.open(opt.rebake / "raw/mask" / f"{key}_m.png"))[:, :, 0] > 0
        alpha_diff = a_old != a_new
        r_change = r_old != r_new
        zone = np.zeros_like(alpha_diff)
        ys, xs = np.nonzero(r_change)
        if len(xs):
            zone[max(0, ys.min() - SHIELD_PAD):ys.max() + SHIELD_PAD + 1,
                 max(0, xs.min() - SHIELD_PAD):xs.max() + SHIELD_PAD + 1] = True
        outside = int((alpha_diff & ~zone).sum())
        shield["sources"] += 1
        shield["alphaDiffPixels"] += int(alpha_diff.sum())
        shield["alphaDiffOutsideShieldZone"] += outside
        if outside:
            shield["worst"].append([key, outside])
    v3_gate = json.loads((V3_PACK / "validation.json").read_text(encoding="utf-8"))["nonAttackGeometryGate"]
    shield["v3ReferenceGate"] = {k: v3_gate[k] for k in ("checked", "alphaMismatchCount", "maskMismatchCount",
                                                           "pivotMismatchCount", "pass")}
    if not (v3_gate["pass"] and v3_gate["checked"] == 800 and v3_gate["alphaMismatchCount"] == 0):
        errors.append("v3 geometry reference is not proven identical to the installed carry atlas")
    shield["worst"] = sorted(shield["worst"], key=lambda r: -r[1])[:10]
    if shield["alphaDiffOutsideShieldZone"]:
        errors.append(f"non-attack alpha changes outside the shield zone: {shield['alphaDiffOutsideShieldZone']} px")
    lim = 0.005 * SPEAR
    if attack_stats["maxTipLineDeviation"] > lim or attack_stats["maxShaftLineAngleDegrees"] >= 1.0 or \
            attack_stats["maxRollChangeDegrees"] > 0.01 or attack_stats["maxYawDeviationDegrees"] >= 3.0 or \
            attack_stats["pennantHorseOverlapPairs"]:
        errors.append(f"attack checks failed: {attack_stats}")
    full = {"status": "pass" if not errors else "fail", "uniqueRendersChecked": len(by_source),
            "nativeAliasesChecked": len(frames), "splitAttackVariants": split,
            "attackChecks": attack_stats, "tipLineDeviationLimit": lim,
            "nonAttackShieldZoneProof": shield, "errors": errors[:50]}
    val["fullTargetValidation"] = full
    val_path.write_text(json.dumps(val, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in full.items() if k != "errors"}, indent=1))
    print("errors:", len(errors), errors[:5])


if __name__ == "__main__":
    main()
