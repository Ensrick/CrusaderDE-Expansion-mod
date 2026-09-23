"""UNIT-05l review sheets and transition audit (offline, PIL only).

Old = the installed 0.8.14 Hobilar atlas (cropped by its own rects/pivots).
New = finished mounted-carry sources. Every tile is aligned on its ground pivot.

Writes into <carry>/review/:
  carry-old-vs-new-idle-walk-canter.png  per facing: old row, new row; idle 0, 1/2,
                                         walk 0, 1/32x, 1/2, 31/32x, canter same
  pennant-direction.png                  new phase-0 idle/walk/canter per facing with the
                                         projected horse-rear arrow (cyan) and cloth
                                         root->free-tip arrow (yellow)
  transition-audit.json                  old/new spear angles, idle->walk/canter and loop
                                         jumps in donor units and new pixels
"""

from __future__ import annotations

import argparse
import json
import math
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SH2 = ROOT / "output/sh2-hobilar"
TARGET = SH2 / "candidates/hobilar-knight-target-v2-20260923"
INSTALLED = SH2 / "candidates/hobilar-knight-idle-opposite-back-flagonly-v1"
INSTALLED_ATLAS_SHA = "cae9b7fb1e121fc4eb25155601907702ed90f93321c77a19e78892abf18d4ecf"
OLD_IDLE_RAW = SH2 / "idle-spear-overlay-opposite-back-wood-6oclock-v1/raw/meta"
COLUMNS = [("lc_idle_1", Fraction(0)), ("lc_idle_1", Fraction(1, 2)),
           ("lc_walk", Fraction(0)), ("lc_walk", Fraction(1, 32)), ("lc_walk", Fraction(1, 2)),
           ("lc_walk", Fraction(31, 32)),
           ("lc_canter", Fraction(0)), ("lc_canter", Fraction(1, 32)), ("lc_canter", Fraction(1, 2)),
           ("lc_canter", Fraction(31, 32))]
SHORT = {"lc_idle_1": "idle", "lc_walk": "walk", "lc_canter": "canter"}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def angle_of(vector: list[float]) -> float:
    return math.degrees(math.atan2(vector[2], math.hypot(vector[0], vector[1])))


def between(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    dot = sum(x * y for x, y in zip(a, b)) / (na * nb)
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carry", type=Path, required=True)
    opt = parser.parse_args()
    carry = opt.carry.resolve()
    review = carry / "review"
    review.mkdir(exist_ok=True)
    import hashlib
    if hashlib.sha256((INSTALLED / "atlas.png").read_bytes()).hexdigest() != INSTALLED_ATLAS_SHA:
        raise ValueError("Installed 0.8.14 atlas candidate changed")
    plan = read(Path(read(TARGET / "job.json")["plan"]))
    key_of = {}
    for record in plan["records"]:
        if record["donorClip"] in SHORT:
            fraction = Fraction(record["targetPhaseFraction"]["numerator"],
                                record["targetPhaseFraction"]["denominator"])
            key_of[(record["donorClip"], record["donorDirection"], fraction)] = record["renderKey"]
    atlas = read(INSTALLED / "atlas.json")
    old_frames = {}
    for frame in atlas["frames"]:
        old_frames.setdefault(frame["sourceKey"], frame)
    old_atlas = Image.open(INSTALLED / "atlas.png").convert("RGBA")

    def old_sprite(key: str):
        frame = old_frames[key]
        r = frame["rect"]
        box = (r["x"], old_atlas.height - r["y"] - r["h"], r["x"] + r["w"], old_atlas.height - r["y"])
        image = old_atlas.crop(box)
        return image, (frame["pivot"]["x"] * r["w"], (1 - frame["pivot"]["y"]) * r["h"])

    def new_sprite(key: str):
        meta = read(carry / "finished/meta" / f"{key}.json")
        image = Image.open(carry / "finished" / meta["outputs"]["color"]["file"]).convert("RGBA")
        pivot = meta["croppedPivotBottomOrigin"]
        return image, (pivot[0] * image.width, (1 - pivot[1]) * image.height)

    def raw_meta(key: str) -> dict | None:
        path = carry / "raw/meta" / f"{key}.json"
        return read(path) if path.is_file() else None

    available = {key for key in key_of.values() if (carry / "finished/meta" / f"{key}.json").is_file()}
    tiles = {}
    for direction in range(8):
        for clip, fraction in COLUMNS:
            key = key_of[(clip, direction, fraction)]
            tiles[("old", direction, clip, fraction)] = old_sprite(key)
            if key in available:
                tiles[("new", direction, clip, fraction)] = new_sprite(key)
    left = max(p[0] for _, p in tiles.values()) + 4
    right = max(i.width - p[0] for i, p in tiles.values()) + 4
    up = max(p[1] for _, p in tiles.values()) + 4
    down = max(i.height - p[1] for i, p in tiles.values()) + 4
    cw, ch = int(left + right), int(up + down)
    font = ImageFont.load_default()
    label_w, head_h, gap = 64, 34, 16
    sheet = Image.new("RGB", (label_w + cw * len(COLUMNS), head_h + 8 * (2 * ch + gap)), (44, 46, 49))
    draw = ImageDraw.Draw(sheet)
    draw.text((6, 4), "UNIT-05l  old = installed 0.8.14 atlas, new = mounted-carry candidate; "
              "pivot-aligned, 1x PPU82. x = managed midpoint sprite.", fill="white", font=font)
    for c, (clip, fraction) in enumerate(COLUMNS):
        suffix = "x" if clip != "lc_idle_1" and fraction.denominator == 32 else ""
        draw.text((label_w + c * cw + 4, 20), f"{SHORT[clip]} {fraction}{suffix}", fill=(255, 220, 120), font=font)
    for direction in range(8):
        for v, variant in enumerate(("old", "new")):
            y = head_h + direction * (2 * ch + gap) + v * ch
            draw.text((4, y + ch // 2 - 6), f"d{direction:02d} {variant}", fill="white", font=font)
            for c, (clip, fraction) in enumerate(COLUMNS):
                x = label_w + c * cw
                tile = Image.new("RGBA", (cw, ch), (70, 72, 76, 255) if variant == "old" else (62, 78, 70, 255))
                item = tiles.get((variant, direction, clip, fraction))
                if item:
                    image, pivot = item
                    tile.alpha_composite(image, (int(round(left - pivot[0])), int(round(up - pivot[1]))))
                sheet.paste(tile.convert("RGB"), (x, y))
                if c in (2, 6):
                    draw.line((x, y, x, y + ch), fill=(200, 200, 200), width=1)
    strip_path = review / "carry-old-vs-new-idle-walk-canter.png"
    sheet.save(strip_path)

    # Pennant direction sheet: new phase-0 frames with measured arrows.
    arrow_cols = [("lc_idle_1", Fraction(0)), ("lc_walk", Fraction(0)), ("lc_canter", Fraction(0))]
    scale = 2
    pw, ph = cw * scale, ch * scale
    psheet = Image.new("RGB", (label_w + pw * 3, head_h + 8 * ph), (44, 46, 49))
    pdraw = ImageDraw.Draw(psheet)
    pdraw.text((6, 4), "New pennant: cyan = horse rear (projected +Y from ground pivot), "
               "yellow = cloth root -> free tip. 2x.", fill="white", font=font)
    for c, (clip, _) in enumerate(arrow_cols):
        pdraw.text((label_w + c * pw + 4, 20), f"{SHORT[clip]} phase 0", fill=(255, 220, 120), font=font)
    for direction in range(8):
        pdraw.text((4, head_h + direction * ph + ph // 2), f"d{direction:02d}", fill="white", font=font)
        for c, (clip, fraction) in enumerate(arrow_cols):
            key = key_of[(clip, direction, fraction)]
            meta = raw_meta(key)
            if key not in available or meta is None:
                continue
            fmeta = read(carry / "finished/meta" / f"{key}.json")
            image, pivot = tiles[("new", direction, clip, fraction)]
            tile = Image.new("RGBA", (cw, ch), (62, 78, 70, 255))
            ox, oy = left - pivot[0], up - pivot[1]
            tile.alpha_composite(image, (int(round(ox)), int(round(oy))))
            tile = tile.resize((pw, ph), Image.Resampling.NEAREST)
            d = ImageDraw.Draw(tile)
            crop = fmeta["cropBoundsTopOrigin"]
            px = meta["projectedPixels"]

            def local(point):
                return ((point[0] - crop[0] + ox) * scale, (point[1] - crop[1] + oy) * scale)
            for start, end, color in ((px["pivot"], px["horseRearArrow"], (60, 230, 230)),
                                      (px["clothRoot"], px["clothTip"], (255, 220, 40))):
                a, b = local(start), local(end)
                d.line((a, b), fill=color, width=3)
                d.ellipse((b[0] - 5, b[1] - 5, b[0] + 5, b[1] + 5), outline=color, width=2)
            rear = meta["rearward"]["rearProjectionNormalized"]
            d.text((4, 4), f"rear dot {rear:+.2f}", fill="white", font=font)
            psheet.paste(tile.convert("RGB"), (label_w + c * pw, head_h + direction * ph))
    direction_path = review / "pennant-direction.png"
    psheet.save(direction_path)

    # Transition audit.
    def old_spear(key: str):
        if key.startswith("lc_idle_1"):
            m = read(OLD_IDLE_RAW / f"{key}.json")
            return m["spear"]["grip"], m["spear"]["tipAfter"], \
                sub(m["freeClothDrape"]["drapedTip"], m["freeClothDrape"]["root"])
        m = read(TARGET / "raw/meta" / f"{key}.json")
        return m["lanceAdjustment"]["gripBefore"], m["lanceAdjustment"]["tipAfter"], m["flagHang"]["axisAfter"]

    report = {"schema": "hobilar-carry-transition-audit-v1", "carry": str(carry),
              "units": "donor world units unless *Pixels", "facings": {}}
    old_angles = {clip: [] for clip in SHORT}
    new_angles = {clip: [] for clip in SHORT}
    new_rear = {clip: [] for clip in SHORT}
    old_rear = {clip: [] for clip in SHORT}
    for key in sorted(key_of.values()):
        clip = next(c for c in SHORT if key.startswith(c + "_d"))
        grip, tip, cloth = old_spear(key)
        old_angles[clip].append(angle_of(sub(tip, grip)))
        old_rear[clip].append(cloth[1] / math.sqrt(sum(v * v for v in cloth)))
        meta = raw_meta(key)
        if meta:
            new_angles[clip].append(meta["spear"]["angleAfterDegrees"])
            new_rear[clip].append(meta["rearward"]["rearProjectionNormalized"])
    rng = lambda xs: [round(min(xs), 2), round(max(xs), 2)] if xs else None  # noqa: E731
    report["spearElevationDegrees"] = {SHORT[c]: {"old": rng(old_angles[c]), "new": rng(new_angles[c]),
                                                  "newSamples": len(new_angles[c])} for c in SHORT}
    report["pennantRearDotNormalized"] = {SHORT[c]: {"old": rng(old_rear[c]), "new": rng(new_rear[c])}
                                          for c in SHORT}
    worst = {}
    pairs = [("idle->walk", ("lc_idle_1", Fraction(0)), ("lc_walk", Fraction(0))),
             ("idle->canter", ("lc_idle_1", Fraction(0)), ("lc_canter", Fraction(0))),
             ("walk->canter", ("lc_walk", Fraction(0)), ("lc_canter", Fraction(0))),
             ("walk loop 31/32->0", ("lc_walk", Fraction(31, 32)), ("lc_walk", Fraction(0))),
             ("canter loop 31/32->0", ("lc_canter", Fraction(31, 32)), ("lc_canter", Fraction(0))),
             ("idle loop 11/12->0", ("lc_idle_1", Fraction(11, 12)), ("lc_idle_1", Fraction(0)))]
    for direction in range(8):
        rows = {}
        for name, a, b in pairs:
            ka, kb = key_of[(a[0], direction, a[1])], key_of[(b[0], direction, b[1])]
            ga, ta, _ = old_spear(ka)
            gb, tb, _ = old_spear(kb)
            row = {"from": ka, "to": kb,
                   "oldSpearRotationDegrees": round(between(sub(ta, ga), sub(tb, gb)), 2),
                   "oldTipMove": round(dist(ta, tb), 2)}
            ma, mb = raw_meta(ka), raw_meta(kb)
            if ma and mb:
                sa, sb = ma["spear"], mb["spear"]
                row.update({
                    "newSpearRotationDegrees": round(between(sub(sa["tipAfter"], sa["grip"]),
                                                             sub(sb["tipAfter"], sb["grip"])), 3),
                    "newTipMove": round(dist(sa["tipAfter"], sb["tipAfter"]), 2),
                    "newClothTipMove": round(dist(ma["rearward"]["freeTip"], mb["rearward"]["freeTip"]), 2)})
                pa, pb = ma["projectedPixels"], mb["projectedPixels"]
                rel = lambda p, name: sub(p[name], p["pivot"])  # noqa: E731
                row["newTipMovePixels"] = round(dist(rel(pa, "tip"), rel(pb, "tip")), 2)
                row["newClothTipMovePixels"] = round(dist(rel(pa, "clothTip"), rel(pb, "clothTip")), 2)
                for field in ("newSpearRotationDegrees", "newTipMovePixels", "newClothTipMovePixels",
                              "oldSpearRotationDegrees"):
                    worst[(name, field)] = max(worst.get((name, field), 0), row[field])
            rows[name] = row
        report["facings"][f"d{direction:02d}"] = rows
    report["worst"] = {f"{name}: {field}": value for (name, field), value in sorted(worst.items())}
    # Adjacent-phase continuity inside each rendered gait loop (full mode only).
    continuity = {}
    for clip in SHORT:
        for direction in range(8):
            fractions = sorted(f for (c, d, f) in key_of if c == clip and d == direction)
            metas = [raw_meta(key_of[(clip, direction, f)]) for f in fractions]
            if not all(metas):
                continue
            jumps = []
            for i in range(len(metas)):
                a, b = metas[i - 1]["projectedPixels"], metas[i]["projectedPixels"]
                jumps.append(max(dist(sub(a["tip"], a["pivot"]), sub(b["tip"], b["pivot"])),
                                 dist(sub(a["clothTip"], a["pivot"]), sub(b["clothTip"], b["pivot"]))))
            continuity.setdefault(SHORT[clip], []).append(round(max(jumps), 2))
    report["maxAdjacentPhaseMovePixels"] = {clip: max(v) for clip, v in continuity.items()}
    audit_path = review / "transition-audit.json"
    audit_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"strips": str(strip_path), "direction": str(direction_path),
                      "audit": str(audit_path), "elevation": report["spearElevationDegrees"],
                      "rear": report["pennantRearDotNormalized"], "worst": report["worst"],
                      "continuity": report["maxAdjacentPhaseMovePixels"]}, indent=2))


if __name__ == "__main__":
    main()
