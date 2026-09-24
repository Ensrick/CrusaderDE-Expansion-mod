"""UNIT-05m/p: pack eight Hobilar coat/pennant atlases onto ONE shared geometry.

Input: a JSON manifest mapping each of the eight appearance names (brown|grey|white|black +
-pennant|-plain, see runtime-research/HobilarAppearance.cs) to a finished single-variant atlas
directory made by scripts/pack-hobilar-knight-atlas.py from that variant's bake. Those inputs
have independent layouts. This script re-packs them so that all eight colour atlases share one
atlas.json (identical rects and pivots), which is what PrivateSpriteRuntime's lazy variant route
expects under HobilarAtlas/variants/:

    atlas.json          shared frame geometry (2,080 body_knight-N[x] names)
    mask-pennant.png    team mask shared by the four pennant variants
    mask-plain.png      team mask shared by the four pennant-less variants
    <coat>-<pennant|plain>.png   eight colour atlases
    validation.json     input/output hashes and checks

Each frame's rect is the union, around its ground pivot, of that frame in all eight inputs, so
pennant-less renders keep their own pixels (real renders without the flag, never masked out).
Refusals: missing or extra variants, differing frame names/sourceKeys/PPU, a coat change that
alters alpha within one pennant state, or team masks that differ between coats. The output must
be a fresh directory; nothing is installed. `--self-test` runs a synthetic check only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

COATS = ("brown", "grey", "white", "black")
NAMES = tuple(f"{coat}-{state}" for state in ("pennant", "plain") for coat in COATS)
PADDING = 2


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("REFUSED: " + message)


def shelf_layout(sizes: dict[str, tuple[int, int]], max_size: int, pow2: bool = False) -> tuple[int, int, dict]:
    """Shelf packing. Height is rounded to a multiple of 64 (non-power-of-two) unless pow2: the
    runtime loads these PNGs as plain RGBA32 sprite textures, so a tight height cuts memory."""
    ordered = sorted(sizes, key=lambda key: (-sizes[key][1], -sizes[key][0], key))
    best = None
    for width in (256, 512, 1024, 2048, 4096, 8192, 16384):
        if width > max_size:
            continue
        x = y = PADDING
        row = 0
        placements = {}
        for key in ordered:
            w, h = sizes[key]
            if w + 2 * PADDING > width:
                break
            if x + w + PADDING > width:
                x, y, row = PADDING, y + row + PADDING, 0
            placements[key] = (x, y)
            x += w + PADDING
            row = max(row, h)
        if len(placements) != len(sizes):
            continue
        needed = y + row + PADDING
        height = 1 << (needed - 1).bit_length() if pow2 else -(-needed // 64) * 64
        if height <= max_size and (best is None or width * height < best[0]):
            best = (width * height, width, height, placements)
    require(best is not None, f"shared variant geometry does not fit within {max_size}px")
    return best[1], best[2], best[3]


def load_variant(directory: Path) -> dict:
    atlas = json.loads((directory / "atlas.json").read_text(encoding="utf-8"))
    frames = {frame["name"]: frame for frame in atlas["frames"]}
    require(len(frames) == len(atlas["frames"]), f"duplicate frame names in {directory}")
    return {"dir": directory, "json": atlas, "frames": frames,
            "color": directory / "atlas.png", "mask": directory / "atlas_m.png"}


def pivot_box(frame: dict, atlas_height: int) -> tuple[int, int, int, int, int, int]:
    """Top-origin crop box (atlas.json rects are bottom-origin) and the pivot's pixel offset."""
    r, p = frame["rect"], frame["pivot"]
    top = atlas_height - r["y"] - r["h"]
    return r["x"], top, r["w"], r["h"], round(p["x"] * r["w"]), round((1 - p["y"]) * r["h"])


def pack(manifest: dict, output: Path, max_size: int, expected_frames: int | None, pow2: bool = False) -> dict:
    require(set(manifest) == set(NAMES), f"manifest must name exactly {', '.join(NAMES)}")
    require(not output.exists(), f"refusing to overwrite {output}")
    variants = {name: load_variant(Path(path)) for name, path in manifest.items()}
    reference = variants[NAMES[0]]
    names = sorted(reference["frames"])
    if expected_frames is not None:
        require(len(names) == expected_frames, f"expected {expected_frames} frames, got {len(names)}")
    ppu = reference["json"].get("pixelsPerUnit")
    for name, variant in variants.items():
        require(sorted(variant["frames"]) == names, f"{name}: frame names differ from {NAMES[0]}")
        require(variant["json"].get("pixelsPerUnit") == ppu, f"{name}: pixelsPerUnit differs")
        for frame in names:
            require(variant["frames"][frame].get("sourceKey") == reference["frames"][frame].get("sourceKey"),
                    f"{name}: {frame} sourceKey differs")
    # Streamed: geometry from atlas.json + PNG headers only, then one input variant decoded at a
    # time (8192^2 atlases are 256 MiB each decoded; all 16 at once would need ~4 GiB).
    heights = {}
    for name, variant in variants.items():
        with Image.open(variant["color"]) as color, Image.open(variant["mask"]) as mask:
            require(color.size == mask.size, f"{name}: colour/mask size differs")
            heights[name] = color.height
    by_key: dict[str, list[str]] = {}
    for frame in names:
        by_key.setdefault(reference["frames"][frame].get("sourceKey") or frame, []).append(frame)
    union, boxes_by = {}, {}
    for key, frames in by_key.items():
        left = top = right = bottom = None
        for name, variant in variants.items():
            boxes = {pivot_box(variant["frames"][frame], heights[name]) for frame in frames}
            require(len({(b[2], b[3], b[4], b[5]) for b in boxes}) == 1,
                    f"{name}: aliases of {key} disagree on size/pivot")
            x, y, w, h, px, py = next(iter(boxes))
            boxes_by[(name, key)] = (x, y, w, h, px, py)
            left = -px if left is None else min(left, -px)
            top = -py if top is None else min(top, -py)
            right = w - px if right is None else max(right, w - px)
            bottom = h - py if bottom is None else max(bottom, h - py)
        union[key] = (left, top, right - left, bottom - top)
    width, height, placements = shelf_layout({k: (v[2], v[3]) for k, v in union.items()}, max_size, pow2)
    output.mkdir(parents=True)
    checks = {"alphaIdenticalWithinPennantState": 0, "maskIdenticalWithinPennantState": 0,
              "colourAlphaEqualsMaskAlpha": 0}
    hashes = {}
    for state in ("pennant", "plain"):
        state_mask = Image.new("RGBA", (width, height))
        reference_digest: dict[str, tuple[str, str]] = {}
        for coat in COATS:
            name = f"{coat}-{state}"
            out_color = Image.new("RGBA", (width, height))
            with Image.open(variants[name]["color"]) as source_color, Image.open(variants[name]["mask"]) as source_mask:
                color_img, mask_img = source_color.convert("RGBA"), source_mask.convert("RGBA")
            for key, (left, top, w, h) in union.items():
                x, y, cw, ch, px, py = boxes_by[(name, key)]
                color = color_img.crop((x, y, x + cw, y + ch))
                mask = mask_img.crop((x, y, x + cw, y + ch))
                require(color.getchannel("A").tobytes() == mask.getchannel("A").tobytes(),
                        f"{name}: colour and mask alpha differ in {key}")
                checks["colourAlphaEqualsMaskAlpha"] += 1
                ox, oy = placements[key]
                at = (ox + (-left - px), oy + (-top - py))
                out_color.paste(color, at)
                digest = (hashlib.sha256(color.getchannel("A").tobytes()).hexdigest() + str(color.size),
                          hashlib.sha256(mask.tobytes()).hexdigest() + str(mask.size))
                if key not in reference_digest:
                    state_mask.paste(mask, at)
                    reference_digest[key] = digest
                else:
                    require(digest[0] == reference_digest[key][0], f"{name}: coat changed the silhouette of {key}")
                    require(digest[1] == reference_digest[key][1],
                            f"{name}: team mask of {key} differs from {COATS[0]}-{state}")
                    checks["alphaIdenticalWithinPennantState"] += 1
                    checks["maskIdenticalWithinPennantState"] += 1
            del color_img, mask_img
            out_color.save(output / f"{name}.png")
            hashes[f"{name}.png"] = sha256(output / f"{name}.png")
            del out_color
            print(f"packed {name}", flush=True)
        state_mask.save(output / f"mask-{state}.png")
        hashes[f"mask-{state}.png"] = sha256(output / f"mask-{state}.png")
        del state_mask
    frames = []
    for frame in names:
        key = reference["frames"][frame].get("sourceKey") or frame
        left, top, w, h = union[key]
        ox, oy = placements[key]
        frames.append({"name": frame, "sourceKey": reference["frames"][frame].get("sourceKey"),
                       "rect": {"x": ox, "y": height - oy - h, "w": w, "h": h},
                       "pivot": {"x": -left / w, "y": 1 - (-top / h)}, "pixelsPerUnit": ppu})
    atlas_json = {"pixelsPerUnit": ppu, "provisional": True, "nativeMappingProvided": True,
                  "schema": "hobilar-variant-shared-geometry-v1", "variants": list(NAMES), "frames": frames}
    (output / "atlas.json").write_text(json.dumps(atlas_json, indent=2) + "\n", encoding="utf-8")
    hashes["atlas.json"] = sha256(output / "atlas.json")
    result = {"schema": "hobilar-variant-atlas-pack-v1", "atlasSize": [width, height],
              "frames": len(frames), "uniqueRects": len(union), "checks": checks,
              "inputs": {name: {"dir": str(v["dir"]), "atlas.png": sha256(v["color"]),
                                "atlas_m.png": sha256(v["mask"]), "atlas.json": sha256(v["dir"] / "atlas.json")}
                         for name, v in variants.items()},
              "outputs": hashes}
    (output / "validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def self_test() -> None:
    """Synthetic 3-frame check: shifted layouts, pennant-only pixels, shared pivots."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        manifest = {}
        for index, name in enumerate(NAMES):
            coat, state = name.split("-")
            directory = root / name
            directory.mkdir()
            color, mask = Image.new("RGBA", (64, 64)), Image.new("RGBA", (64, 64))
            frames = []
            for f, key in enumerate(("a", "b", "c")):
                x, y = 2 + f * 20 + (index % 3), 4 + (index % 2)   # different layout per input
                w, h = (14, 20) if state == "pennant" else (10, 20)   # flag widens the render
                shade = 40 + 50 * COATS.index(coat)
                for yy in range(h):
                    for xx in range(w):
                        body = xx < 10
                        color.putpixel((x + xx, y + yy), (shade, shade, shade, 255) if body else (250, 250, 250, 255))
                        mask.putpixel((x + xx, y + yy), (0, 0, 0, 255) if body else (255, 0, 0, 255))
                pivot_x = 5 / w
                frames.append({"name": f"body_knight-{f}", "sourceKey": key,
                               "rect": {"x": x, "y": 64 - y - h, "w": w, "h": h},
                               "pivot": {"x": pivot_x, "y": 0.1}, "pixelsPerUnit": 82.0})
            color.save(directory / "atlas.png")
            mask.save(directory / "atlas_m.png")
            (directory / "atlas.json").write_text(json.dumps({"pixelsPerUnit": 82.0, "frames": frames}))
            manifest[name] = str(directory)
        result = pack(manifest, root / "out", 256, 3)
        shared = json.loads((root / "out/atlas.json").read_text())
        require(result["uniqueRects"] == 3 and all(f["rect"]["w"] == 14 for f in shared["frames"]),
                "self-test: union rect must cover the pennant")
        plain = Image.open(root / "out/grey-plain.png")
        frame = shared["frames"][0]
        x, top = frame["rect"]["x"], result["atlasSize"][1] - frame["rect"]["y"] - frame["rect"]["h"]
        require(plain.getpixel((x + 12, top + 5))[3] == 0, "self-test: plain variant must not contain flag pixels")
        require(plain.getpixel((x + 3, top + 5))[:3] == (90, 90, 90), "self-test: grey coat pixel misplaced")
        print("SELF-TEST PASS", json.dumps({"atlasSize": result["atlasSize"], "checks": result["checks"]}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, help="JSON {appearanceName: finishedAtlasDir}")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-dimension", type=int, default=8192, choices=(4096, 8192, 16384))
    parser.add_argument("--pow2", action="store_true", help="power-of-two height (default: multiple of 64)")
    parser.add_argument("--self-test", action="store_true")
    opt = parser.parse_args()
    if opt.self_test:
        self_test()
        return
    require(opt.manifest is not None and opt.output is not None, "--manifest and --output are required")
    manifest = json.loads(opt.manifest.read_text(encoding="utf-8"))
    result = pack(manifest, opt.output.resolve(), opt.max_dimension, 2080, opt.pow2)
    print(json.dumps({k: result[k] for k in ("atlasSize", "frames", "uniqueRects", "checks")}, indent=2))


if __name__ == "__main__":
    sys.exit(main())
