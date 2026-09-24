"""UNIT-05m/p: full validation of the shared-geometry Hobilar variant pack.

Checks, writing `fullVariantValidation` into <pack>/validation.json (hash fields untouched):

1. atlas.json carries exactly the 2,080 native body_knight names of the base pack (the installed
   v5 split-attack pack), each with the same sourceKey, PPU 82, a rect inside the atlas and a pivot
   in (0, 1); aliases of one sourceKey share one rect.
2. Every file named in validation.json "outputs" still has its recorded SHA-256; eight colour
   atlases + two masks, all the same size.
3. For every variant and every unique source: the decoded shared-atlas crop, aligned on the ground
   pivot, equals that variant's own validated single pack crop (colour and team mask, pixel exact),
   and every pixel of the shared rect outside that crop is transparent.
4. Per coat: the plain render's opaque pixels are a subset of the pennant render's (removing the
   flag can only remove pixels); the plain variant has no team-mask pixels outside the pennant's.
5. Budget: bytes on disk and decoded RGBA32 bytes per texture, and the worst case with all eight
   variants resident (colour atlases + both masks, non-readable GPU copies only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

COATS = ("brown", "grey", "white", "black")
STATES = ("pennant", "plain")
NAMES = tuple(f"{c}-{s}" for s in STATES for c in COATS)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def frame_box(frame: dict, height: int) -> tuple[int, int, int, int]:
    r = frame["rect"]
    top = height - r["y"] - r["h"]
    return r["x"], top, r["x"] + r["w"], top + r["h"]


def pivot_px(frame: dict) -> tuple[int, int]:
    r, p = frame["rect"], frame["pivot"]
    return round(p["x"] * r["w"]), round((1 - p["y"]) * r["h"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", type=Path, required=True, help="shared-geometry variant pack")
    ap.add_argument("--manifest", type=Path, required=True, help="{variant: single-variant pack dir}")
    ap.add_argument("--base", type=Path, required=True, help="validated base pack (v5) for frame names")
    opt = ap.parse_args()
    pack, errors = opt.pack.resolve(), []
    validation_path = pack / "validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    manifest = json.loads(opt.manifest.read_text(encoding="utf-8"))
    shared = json.loads((pack / "atlas.json").read_text(encoding="utf-8"))
    base = json.loads((opt.base / "atlas.json").read_text(encoding="utf-8"))
    base_keys = {f["name"]: f["sourceKey"] for f in base["frames"]}
    frames = {f["name"]: f for f in shared["frames"]}
    # 1
    if len(frames) != 2080 or set(frames) != set(base_keys):
        errors.append("frame names differ from the base pack")
    for name, frame in frames.items():
        if frame.get("sourceKey") != base_keys.get(name):
            errors.append(f"{name}: sourceKey differs from base")
        if frame.get("pixelsPerUnit") != 82.0 or not (0 < frame["pivot"]["x"] < 1 and 0 < frame["pivot"]["y"] < 1):
            errors.append(f"{name}: PPU/pivot invalid")
    # 2
    for file, digest in validation["outputs"].items():
        if sha(pack / file) != digest:
            errors.append(f"{file}: hash changed")
    sizes = {}
    for file in [f"{n}.png" for n in NAMES] + [f"mask-{s}.png" for s in STATES]:
        with Image.open(pack / file) as im:
            sizes[file] = im.size
    if len(set(sizes.values())) != 1:
        errors.append(f"atlas sizes differ: {sizes}")
    width, height = next(iter(sizes.values()))
    for frame in frames.values():
        x0, y0, x1, y1 = frame_box(frame, height)
        if x0 < 0 or y0 < 0 or x1 > width or y1 > height:
            errors.append(f"{frame['name']}: rect outside atlas")
    by_key: dict[str, dict] = {}
    for frame in frames.values():
        by_key.setdefault(frame["sourceKey"], frame)
        if frame_box(by_key[frame["sourceKey"]], height) != frame_box(frame, height):
            errors.append(f"{frame['name']}: aliases of {frame['sourceKey']} use different rects")
    # 3 + 4
    opaque: dict[tuple[str, str], np.ndarray] = {}  # np.packbits of the shared rect
    team: dict[tuple[str, str], np.ndarray] = {}
    compared = 0
    for state in STATES:
        with Image.open(pack / f"mask-{state}.png") as m:
            shared_mask = np.asarray(m.convert("RGBA"))
        for coat in COATS:
            name = f"{coat}-{state}"
            single_dir = Path(manifest[name])
            single = {f["sourceKey"]: f for f in json.loads((single_dir / "atlas.json").read_text(encoding="utf-8"))["frames"]}
            with Image.open(pack / f"{name}.png") as c:
                shared_color = np.asarray(c.convert("RGBA"))
            with Image.open(single_dir / "atlas.png") as c, Image.open(single_dir / "atlas_m.png") as m:
                single_color, single_mask = np.asarray(c.convert("RGBA")), np.asarray(m.convert("RGBA"))
            single_height = single_color.shape[0]
            for key, frame in by_key.items():
                sx0, sy0, sx1, sy1 = frame_box(frame, height)
                spx, spy = pivot_px(frame)
                own = single[key]
                ox0, oy0, ox1, oy1 = frame_box(own, single_height)
                opx, opy = pivot_px(own)
                dx, dy = spx - opx, spy - opy
                region_c = shared_color[sy0:sy1, sx0:sx1]
                region_m = shared_mask[sy0:sy1, sx0:sx1]
                src_c = single_color[oy0:oy1, ox0:ox1]
                src_m = single_mask[oy0:oy1, ox0:ox1]
                h, w = src_c.shape[:2]
                if dx < 0 or dy < 0 or dy + h > region_c.shape[0] or dx + w > region_c.shape[1]:
                    errors.append(f"{name}/{key}: own crop does not fit the shared rect")
                    continue
                inner_c = region_c[dy:dy + h, dx:dx + w]
                inner_m = region_m[dy:dy + h, dx:dx + w]
                if not np.array_equal(inner_c, src_c) or not np.array_equal(inner_m, src_m):
                    errors.append(f"{name}/{key}: shared pixels differ from its own pack")
                outside = region_c[:, :, 3].copy()
                outside[dy:dy + h, dx:dx + w] = 0
                if outside.any():
                    errors.append(f"{name}/{key}: opaque pixels outside its crop")
                opaque[(name, key)] = np.packbits(region_c[:, :, 3] > 0)  # packed: ~90 MB for all
                team[(name, key)] = np.packbits(region_m[:, :, 0] > 0)
                compared += 1
            del shared_color, single_color, single_mask
            print(f"checked {name}", flush=True)
        del shared_mask
    subset_violations = revealed_team = 0
    for coat in COATS:
        for key in by_key:
            plain, pennant = opaque[(f"{coat}-plain", key)], opaque[(f"{coat}-pennant", key)]
            if np.any(plain & ~pennant):
                subset_violations += 1
                errors.append(f"{coat}/{key}: plain has opaque pixels the pennant render lacks")
            if np.any(team[(f"{coat}-plain", key)] & ~team[(f"{coat}-pennant", key)]):
                revealed_team += 1  # team cross that the flag hid: expected, reported only
    # 5
    disk = {file: (pack / file).stat().st_size for file in sizes}
    decoded = width * height * 4
    budget = {"atlasSize": [width, height], "decodedBytesPerTexture": decoded,
              "diskBytes": disk, "diskBytesTotal": sum(disk.values()),
              "worstCaseResidentBytes": decoded * (len(NAMES) + len(STATES)),
              "note": "RGBA32, no mipmaps; variants load non-readable (GPU copy only) on first use"}
    result = {"status": "pass" if not errors else "fail", "errors": errors[:200], "errorCount": len(errors),
              "framesChecked": len(frames), "uniqueSources": len(by_key), "variantSourcesCompared": compared,
              "plainSubsetViolations": subset_violations, "plainRevealedTeamSources": revealed_team, "budget": budget}
    validation["fullVariantValidation"] = result
    validation_path.write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "errors"}, indent=2))
    if errors:
        raise SystemExit("FAIL: " + "; ".join(errors[:5]))


if __name__ == "__main__":
    main()
