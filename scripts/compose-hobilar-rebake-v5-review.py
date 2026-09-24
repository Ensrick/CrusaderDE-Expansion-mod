"""UNIT-05j v5 review: two procedural attacks (A underhand on the even attack block 576-719,
B overhand on the odd block 1296-1439) vs installed 0.8.32 and the native Knight lance attack.

Writes into --out:
* overview-8-facings.png         idle/walk/canter (installed | v5 | Knight) + attack A and B at the peak
* attack-peak-p<N>-knight-vs-hobilar.png   Knight | installed | v5 A | v5 B, every facing
* attack-strips-d<f>.png, attack-d<f>.gif  all 18 phases: installed | A | B | Knight
* lighting-review.png            Ranger-format sheet (attack column = B)
* spear-path-A.png / spear-path-B.png      top-down and side view of shaft, tip path and
                                 strike line per phase, horse outline, pennant (model units)
* checks.json                    per-frame automated checks aggregated over every facing
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("v3review", ROOT / "scripts/compose-hobilar-rebake-v3-review.py")
v3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v3)
BG = v3.BG
PEAK = 7


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True, help="packed v5 candidate atlas")
    parser.add_argument("--rebake", type=Path, required=True, help="rebake-v5-* directory (raw meta)")
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    old, new = v3.AtlasSource(opt.old), v3.AtlasSource(opt.new)
    plan = json.loads(v3.PLAN.read_text(encoding="utf-8"))
    name = {(r["nativeBlock"], r["targetPhaseIndex"], r["nativeFacing"]): r["sprite"]
            for r in plan["records"] if not r["sprite"].endswith("x")}
    opt.out.mkdir(parents=True, exist_ok=True)
    small, big = v3.font(14), v3.font(18)

    # ---- overview
    scale = v3.SCALE
    cell_w, cell_h = int(170 * scale), int(150 * scale)
    cols = [(f"{lab} {who}", blk, ph, who) for lab, blk, ph in
            (("idle", "idle_odd", 0), ("walk", "move_a_odd", 0), ("canter", "move_b_odd", 0))
            for who in ("installed", "v5", "Knight")] + [
        (f"attack p{PEAK} installed", "attack_odd", PEAK, "installed"),
        (f"attack A (underhand) p{PEAK}", "attack_even", PEAK, "v5"),
        (f"attack B (overhand) p{PEAK}", "attack_odd", PEAK, "v5"),
        (f"Knight lance p{PEAK}", "attack_odd", PEAK, "Knight")]
    sheet = Image.new("RGBA", (60 + cell_w * len(cols), 60 + cell_h * 8), BG + (255,))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 6), "Hobilar v5: installed 0.8.32 | v5 (native-v7c light, shaded pennant, forearm shield, "
              "procedural attacks) | native Knight. Equal world scale.", fill="white", font=big)
    for c, (label, *_rest) in enumerate(cols):
        draw.text((60 + c * cell_w + 4, 32), label, fill="white", font=small)
    for facing in range(8):
        y0 = 60 + facing * cell_h
        draw.text((6, y0 + cell_h // 2), f"f{facing}", fill="white", font=big)
        for c, (label, blk, ph, who) in enumerate(cols):
            sprite = name[(blk, ph, facing)]
            item = old.get(sprite) if who == "installed" else new.get(sprite) if who == "v5" else v3.native(sprite)
            v3.place(sheet, item, (60 + c * cell_w + cell_w // 2, y0 + cell_h - 18))
    sheet.convert("RGB").save(opt.out / "overview-8-facings.png")

    # ---- peak comparison
    pscale, pw, ph_ = 3, 190 * 3, 175 * 3
    peak = Image.new("RGBA", (40 + 4 * pw, 50 + 8 * ph_), BG + (255,))
    d = ImageDraw.Draw(peak)
    d.text((8, 8), f"Attack peak p{PEAK}: native Knight (lance) | installed | v5 A underhand | v5 B overhand. "
           "Equal world scale, 3x.", fill="white", font=big)
    for facing in range(8):
        y0 = 50 + facing * ph_
        d.text((4, y0 + 10), f"f{facing}", fill="white", font=big)
        items = (("native Knight", v3.native(name[("attack_odd", PEAK, facing)])),
                 ("installed", old.get(name[("attack_odd", PEAK, facing)])),
                 ("v5 A underhand", new.get(name[("attack_even", PEAK, facing)])),
                 ("v5 B overhand", new.get(name[("attack_odd", PEAK, facing)])))
        for c, (label, item) in enumerate(items):
            v3.place(peak, item, (40 + c * pw + pw // 2, y0 + ph_ - 20), pscale)
            d.text((40 + c * pw + 6, y0 + 4), label, fill="white", font=small)
    peak.convert("RGB").save(opt.out / f"attack-peak-p{PEAK}-knight-vs-hobilar.png")

    # ---- strips + gifs
    for facing in range(8):
        col, row_h = 240, 215
        strip = Image.new("RGBA", (70 + 18 * col, 30 + 4 * row_h), BG + (255,))
        sd = ImageDraw.Draw(strip)
        frames = []
        for p in range(18):
            row = [old.get(name[("attack_odd", p, facing)]), new.get(name[("attack_even", p, facing)]),
                   new.get(name[("attack_odd", p, facing)]), v3.native(name[("attack_odd", p, facing)])]
            for r, item in enumerate(row):
                v3.place(strip, item, (70 + p * col + col // 2, 30 + (r + 1) * row_h - 18), 1.0)
            frames.append(row)
            sd.text((70 + p * col + 4, 8), f"p{p}", fill="white", font=small)
        for r, label in enumerate(("installed", "v5 A", "v5 B", "Knight")):
            sd.text((2, 30 + r * row_h + 10), label, fill="white", font=small)
        strip.convert("RGB").save(opt.out / f"attack-strips-d{facing}.png")
        gif = []
        for row in frames:
            frame = Image.new("RGBA", (4 * cell_w, cell_h + 24), BG + (255,))
            fd = ImageDraw.Draw(frame)
            for i, (item, label) in enumerate(zip(row, ("installed", "v5 A underhand", "v5 B overhand",
                                                        "native Knight"))):
                v3.place(frame, item, (i * cell_w + cell_w // 2, cell_h))
                fd.text((i * cell_w + 6, 4), label, fill="white", font=small)
            gif.append(frame.convert("P", palette=Image.ADAPTIVE))
        gif[0].save(opt.out / f"attack-d{facing}.gif", save_all=True, append_images=gif[1:], duration=90, loop=0)

    v3.lighting_review(old, new, name, opt.out, "v5")

    # ---- spear path diagnostics and checks
    checks = {}
    for variant, suffix in (("A", ""), ("B", "-B")):
        metas = {}
        for path in sorted((opt.rebake / "raw/meta").glob(f"lc_stationary_attack_d*{suffix}.json")):
            if not suffix and path.stem.endswith("-B"):
                continue
            meta = json.loads(path.read_text(encoding="utf-8"))
            metas.setdefault(meta["targetPhaseIndex"], []).append(meta)
        rows = []
        for p in range(18):
            ds = [m["detail"] for m in metas[p]]
            rows.append({"phase": p, "facings": len(ds), "blend": ds[0]["blend"], "travel": ds[0]["travel"],
                         "maxYawDeviationDegrees": max(x["yawDeviationDegrees"] for x in ds),
                         "maxRollChangeDegrees": max(x["rollChangeDegrees"] for x in ds),
                         "maxTipLineDeviation": max((x["tipLineDeviation"] or 0) for x in ds),
                         "maxShaftLineAngleDegrees": max((x["shaftLineAngleDegrees"] or 0) for x in ds),
                         "tipZ": ds[0]["tipZ"], "horseHeadTopZ": ds[0]["horseHeadTopZ"],
                         "pennantHorseOverlapPairs": max(x["pennantHorseOverlapPairs"] for x in ds),
                         "minPennantHorseDistance": min(x["pennantHorseMinDistance"] for x in ds),
                         "wristBendDegrees": ds[0]["ik"]["wristBendDegrees"],
                         "tip": ds[0]["tip"], "grip": ds[0]["grip"], "hand": ds[0]["hand"],
                         "cloth": ds[0]["clothVertices"]})
        tips = [r["tip"] for r in rows]
        hands = [r["hand"] for r in rows]
        tip_steps = [math.dist(tips[i], tips[i + 1]) for i in range(17)]
        hand_steps = [math.dist(hands[i], hands[i + 1]) for i in range(17)]
        moving = [s for s in tip_steps if s > 0.5]
        horse = next(m["detail"]["horseXYZ"] for m in metas[0] if m["detail"].get("horseXYZ"))
        checks[variant] = {
            "frames": sum(r["facings"] for r in rows),
            "maxYawDeviationDegrees": max(r["maxYawDeviationDegrees"] for r in rows),
            "maxRollChangeDegrees": max(r["maxRollChangeDegrees"] for r in rows),
            "maxTipLineDeviation": max(r["maxTipLineDeviation"] for r in rows),
            "tipLineDeviationLimit": 0.005 * 286.79254,
            "maxShaftLineAngleDegrees": max(r["maxShaftLineAngleDegrees"] for r in rows),
            "pennantHorseOverlapPairs": max(r["pennantHorseOverlapPairs"] for r in rows),
            "minPennantHorseDistance": min(r["minPennantHorseDistance"] for r in rows),
            "peakTipZ": rows[PEAK]["tipZ"], "horseHeadTopZ": rows[PEAK]["horseHeadTopZ"],
            "maxWristBendDegrees": max(r["wristBendDegrees"] for r in rows),
            "tipSteps": [round(s, 1) for s in tip_steps], "handSteps": [round(s, 1) for s in hand_steps],
            "tipStepMaxMinRatio": round(max(moving) / min(moving), 2),
            "perPhase": [{k: v for k, v in r.items() if k not in ("cloth",)} for r in rows]}
        # plot: top (x right, -y up = horse front up) and side (-y right = front, z up)
        W, H, s = 1500, 760, 1.0
        img = Image.new("RGB", (W, H), (245, 244, 240))
        dr = ImageDraw.Draw(img)
        def top(v):   # x across, horse front (-y) up
            return (380 + v[0] * s, 420 + v[1] * s)

        def side(v):  # horse front (-y) to the right, z up
            return (1000 - v[1] * s, 720 - v[2] * s)

        for title, x0, px in (("TOP-DOWN (x across, horse front up)", 20, top),
                              ("SIDE (horse front right, z up)", 760, side)):
            dr.text((x0, 10), f"attack {variant}: {title}", fill="black", font=big)
            for hv in horse:
                dr.point(px(hv), fill=(170, 150, 120))
            for r in rows:
                colour = (200, 40, 40) if r["blend"] >= 1.0 else (60, 90, 200)
                dr.line([px(r["grip"]), px(r["tip"])], fill=colour, width=1)
                tx, ty = px(r["tip"])
                dr.ellipse([tx - 3, ty - 3, tx + 3, ty + 3], outline=colour)
                for cv in r["cloth"][::3]:
                    dr.point(px(cv), fill=(120, 120, 120))
            dr.line([px(tp) for tp in tips], fill=(20, 20, 20), width=1)
        dr.text((20, H - 50), "red = strike frames (tip on one straight line), blue = raise/lower frames; "
                f"max tip deviation {checks[variant]['maxTipLineDeviation']:.4f}u (limit 1.434u), "
                f"shaft/line {checks[variant]['maxShaftLineAngleDegrees']:.3f} deg, yaw <= "
                f"{checks[variant]['maxYawDeviationDegrees']:.2f} deg, roll {checks[variant]['maxRollChangeDegrees']:.3f} deg, "
                f"pennant-horse overlaps {checks[variant]['pennantHorseOverlapPairs']}", fill="black", font=small)
        img.save(opt.out / f"spear-path-{variant}.png")
    (opt.out / "checks.json").write_text(json.dumps(checks, indent=1) + "\n", encoding="utf-8")
    print(opt.out)


if __name__ == "__main__":
    main()
