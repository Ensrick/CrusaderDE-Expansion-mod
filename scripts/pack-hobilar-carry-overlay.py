"""UNIT-05l: build a Hobilar atlas replacing idle, walk and canter poses only.

Input is a complete ``hobilar-knight-carry-overlay-v1`` manifest: 96 idle +
256 walk + 256 canter = 608 finished sources covering 384 + 512 + 512 = 1,408
native aliases including managed ``x`` midpoints. The frozen v2 atlas is
read-only; its 336 attack/death sources (672 aliases) are decoded, repacked
without pixel or pivot changes and checked again after save. No game process,
Blender process or installed mod directory is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "output/sh2-hobilar/candidates"
FROZEN_BASE = CANDIDATES / "hobilar-knight-atlas-v2-20260923"
FROZEN_TARGET = CANDIDATES / "hobilar-knight-target-v2-20260923"
BASE_SHAS = {
    "atlas.png": "e057a1b8ebc7622bbec96c07202dbc8c821c89d7e728ffa7221d08296606279d",
    "atlas_m.png": "0d42e2f2ff01abc01cf4b7e5208e0a430309c062fea9bda44e47a5309354defd",
    "atlas.json": "afecb6241c0483de67eb63dfc63e0ef8d864887880ababb9054f939a7e67cb41",
}
JOB_SHA = "59b3065b72016ef3e30cca91484535c5575577bf7598ae4f22e657f9ba8de8f8"
ALIAS_SHA = "823733d1aa281265550c8edd20355be6b93931ae140e4d69207e40b35bdd63df"
PPU = 82.0
GREEN_INTERCEPT = 189.84
GREEN_SLOPE_NATIVE_64 = 2.23457
PADDING = 2
CARRY_PREFIXES = ("lc_idle_1_d", "lc_walk_d", "lc_canter_d")
NAME_PATTERN = re.compile(r"body_knight-(\d+)(x?)\Z")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pixel_sha(image: Image.Image) -> str:
    return hashlib.sha256(image.tobytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verified_relative(root: Path, entry: dict, label: str) -> Path:
    require(isinstance(entry, dict) and set(entry) == {"file", "sha256"},
            f"{label}: expected file and SHA-256")
    path = (root / entry["file"]).resolve()
    require(path.is_relative_to(root) and path.is_file(), f"{label}: missing or outside overlay")
    require(sha256(path) == entry["sha256"], f"{label}: SHA-256 mismatch")
    return path


def is_carry_key(key: str) -> bool:
    return key.startswith(CARRY_PREFIXES)


def validated_base() -> tuple[dict, dict, dict[str, list[dict]], set[str]]:
    base = FROZEN_BASE.resolve()
    for filename, expected in BASE_SHAS.items():
        require(sha256(base / filename) == expected, f"Frozen base {filename} changed")
    validation = read_json(base / "validation.json")
    require(validation.get("schema") == "hobilar-knight-atlas-pack-v1" and
            validation.get("nativeFrames") == 2080 and
            validation.get("uniqueDirectRenders") == 944 and
            validation.get("jobSha256") == JOB_SHA and
            validation.get("pixelsPerUnit") == PPU and
            validation.get("atlasSha256") == BASE_SHAS["atlas.png"] and
            validation.get("maskSha256") == BASE_SHAS["atlas_m.png"] and
            validation.get("atlasJsonSha256") == BASE_SHAS["atlas.json"] and
            validation.get("nativeAliasesSha256") == ALIAS_SHA and
            sha256(FROZEN_TARGET / "job.json") == JOB_SHA and
            sha256(FROZEN_TARGET / "native-aliases.json") == ALIAS_SHA,
            "Frozen base validation differs")
    atlas = read_json(base / "atlas.json")
    frames = atlas.get("frames")
    require(atlas.get("pixelsPerUnit") == PPU and
            atlas.get("sourceJobSha256") == JOB_SHA and
            isinstance(frames, list) and len(frames) == 2080,
            "Frozen base atlas mapping differs")
    by_key: dict[str, list[dict]] = defaultdict(list)
    names = set()
    for frame in frames:
        name, key = frame["name"], frame["sourceKey"]
        require(NAME_PATTERN.fullmatch(name) is not None and name not in names and
                frame["pixelsPerUnit"] == PPU, f"Invalid frozen native frame: {name}")
        names.add(name)
        by_key[key].append(frame)
    require(len(by_key) == 944, "Frozen unique source count differs")
    for key, group in by_key.items():
        first = group[0]
        require(all(row["rect"] == first["rect"] and row["pivot"] == first["pivot"] and
                    row["pixelsPerUnit"] == first["pixelsPerUnit"] for row in group),
                f"{key}: aliased frames have different rects or pivots")
    carry_keys = {key for key in by_key if is_carry_key(key)}
    require(len(carry_keys) == 608 and
            sum(is_carry_key(frame["sourceKey"]) for frame in frames) == 1408 and
            sum(frame["name"].endswith("x") and is_carry_key(frame["sourceKey"])
                for frame in frames) == 512,
            "Frozen carry mapping is not exactly 608 sources / 1,408 aliases (512 x midpoints)")
    return atlas, validation, by_key, carry_keys


def valid_pair(value: object, label: str) -> tuple[float, float]:
    require(isinstance(value, list) and len(value) == 2 and
            all(isinstance(v, (float, int)) and math.isfinite(v) and 0 <= v <= 1 for v in value),
            f"{label}: invalid normalized pivot")
    return float(value[0]), float(value[1])


def load_overlay(overlay: Path, by_key: dict[str, list[dict]], carry_keys: set[str]) -> tuple[dict, dict]:
    path = overlay / "carry-overlay.json"
    manifest = read_json(path)
    require(manifest.get("schema") == "hobilar-knight-carry-overlay-v1" and
            manifest.get("mode") == "full" and manifest.get("samples") == 64 and
            manifest.get("baseJobSha256") == JOB_SHA and
            manifest.get("pixelsPerUnit") == PPU and
            manifest.get("baseAtlasSha256") == BASE_SHAS["atlas.png"] and
            manifest.get("baseMaskSha256") == BASE_SHAS["atlas_m.png"] and
            manifest.get("baseJsonSha256") == BASE_SHAS["atlas.json"],
            "Carry overlay is not a full 64-sample render tied to the frozen v2 atlas and PPU 82")
    entries = manifest.get("sources")
    require(isinstance(entries, list) and len(entries) == 608,
            "Carry overlay must contain exactly 608 finished sources")
    keyed = {}
    frozen_aliases = read_json(FROZEN_TARGET / "native-aliases.json")
    frozen_meta_hash = {}
    for row in frozen_aliases["aliases"]:
        key = row["renderKey"]
        if key in carry_keys:
            previous = frozen_meta_hash.setdefault(key, row["finishedMeta"]["sha256"])
            require(previous == row["finishedMeta"]["sha256"],
                    f"{key}: frozen aliases disagree on metadata hash")
    require(set(frozen_meta_hash) == carry_keys, "Frozen carry metadata coverage differs")
    for entry in entries:
        key = entry.get("sourceKey")
        require(key in carry_keys and key not in keyed, f"Unexpected or duplicate carry source: {key}")
        paths = {kind: verified_relative(overlay, entry[kind], f"{key} {kind}")
                 for kind in ("color", "mask", "meta")}
        meta = read_json(paths["meta"])
        require(meta.get("schema") == "hobilar-knight-carry-overlay-source-v1" and
                meta.get("sourceKey") == key and
                meta.get("baseJobSha256") == JOB_SHA and
                meta.get("pixelsPerUnit") == PPU and
                sorted(meta.get("nativeAliases", [])) == sorted(row["name"] for row in by_key[key]) and
                meta.get("outputs", {}).get("color", {}).get("sha256") == entry["color"]["sha256"] and
                meta.get("outputs", {}).get("mask", {}).get("sha256") == entry["mask"]["sha256"],
                f"{key}: finished metadata does not match exact native aliases or PNG hashes")
        canvas, crop, size = meta.get("sourceCanvas"), meta.get("cropBoundsTopOrigin"), meta.get("cropSize")
        require(canvas == [512, 512] and isinstance(crop, list) and len(crop) == 4 and
                all(isinstance(v, int) for v in crop) and
                0 < crop[0] < crop[2] < canvas[0] and
                0 < crop[1] < crop[3] < canvas[1] and
                size == [crop[2] - crop[0], crop[3] - crop[1]],
                f"{key}: invalid or canvas-clipped sprite crop")
        origin = valid_pair(meta.get("originalPivotBottomOrigin"), f"{key} original")
        pivot = valid_pair(meta.get("croppedPivotBottomOrigin"), f"{key} cropped")
        frozen_meta = read_json(FROZEN_TARGET / "finished/meta" / f"{key}.json")
        require(sha256(FROZEN_TARGET / "finished/meta" / f"{key}.json") == frozen_meta_hash[key] and
                frozen_meta.get("jobSha256") == JOB_SHA and
                frozen_meta.get("renderKey") == key and
                all(abs(origin[i] - frozen_meta["originalPivotBottomOrigin"][i]) < 1e-7
                    for i in (0, 1)),
                f"{key}: ground pivot changed from frozen target")
        ground_y = (1 - origin[1]) * canvas[1]
        expected_pivot = ((origin[0] * canvas[0] - crop[0]) / size[0],
                          1 - (ground_y - crop[1]) / size[1])
        require(all(abs(pivot[i] - expected_pivot[i]) < 1e-6 for i in (0, 1)),
                f"{key}: cropped pivot does not preserve the ground anchor")
        with Image.open(paths["color"]) as color_file, Image.open(paths["mask"]) as mask_file:
            require(color_file.format == mask_file.format == "PNG" and
                    color_file.mode == mask_file.mode == "RGBA" and
                    list(color_file.size) == size and mask_file.size == color_file.size,
                    f"{key}: expected equal-size RGBA PNGs")
            color, mask = color_file.copy(), mask_file.copy()
        color_pixels = np.asarray(color)
        mask_pixels = np.asarray(mask)
        require(np.array_equal(color_pixels[:, :, 3], mask_pixels[:, :, 3]) and
                np.any(color_pixels[:, :, 3]) and not np.any(mask_pixels[:, :, 2]) and
                np.any(mask_pixels[:, :, 0]) and
                not np.any(mask_pixels[mask_pixels[:, :, 3] == 0, :3]),
                f"{key}: beauty/team alpha, blue or team pixels invalid")
        expected_green = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_NATIVE_64 * 64 / PPU *
                                        (np.arange(crop[1], crop[3])[:, None] - ground_y)),
                                 0, 255).astype(np.uint8)
        visible = mask_pixels[:, :, 3] > 0
        require(np.array_equal(mask_pixels[:, :, 1][visible],
                               np.broadcast_to(expected_green, mask_pixels[:, :, 1].shape)[visible]),
                f"{key}: native cutaway G channel differs")
        team_pixels = int(np.count_nonzero(mask_pixels[:, :, 0]))
        require(meta.get("teamPixels") == team_pixels,
                f"{key}: team pixel count differs from finished metadata")
        keyed[key] = {"color": color, "mask": mask, "pivot": pivot,
                      "teamPixels": team_pixels, "metaSha256": entry["meta"]["sha256"]}
    require(set(keyed) == carry_keys, "Carry overlay source set differs from frozen mapping")
    return manifest, keyed


def base_sources(by_key: dict[str, list[dict]]) -> dict[str, dict]:
    sources = {}
    with Image.open(FROZEN_BASE / "atlas.png") as color_atlas, \
         Image.open(FROZEN_BASE / "atlas_m.png") as mask_atlas:
        require(color_atlas.mode == mask_atlas.mode == "RGBA" and
                color_atlas.size == mask_atlas.size == (4096, 8192),
                "Frozen atlas dimensions or color mode differ")
        for key, group in by_key.items():
            rect = group[0]["rect"]
            x, y, w, h = (rect[field] for field in ("x", "y", "w", "h"))
            require(all(isinstance(v, int) for v in (x, y, w, h)) and
                    x >= 0 and y >= 0 and w > 0 and h > 0 and
                    x + w <= color_atlas.width and y + h <= color_atlas.height,
                    f"{key}: bad frozen rectangle")
            box = (x, color_atlas.height - y - h, x + w, color_atlas.height - y)
            sources[key] = {"color": color_atlas.crop(box), "mask": mask_atlas.crop(box),
                            "pivot": (group[0]["pivot"]["x"], group[0]["pivot"]["y"])}
    return sources


def choose_layout(sources: dict[str, dict], max_dimension: int) -> tuple[int, int, dict]:
    ordered = sorted(sources, key=lambda key: (-sources[key]["color"].height,
                                               -sources[key]["color"].width, key))
    choices = []
    for width in (2048, 4096, 8192, 16384):
        if width > max_dimension:
            continue
        x = y = PADDING
        row_height = 0
        placements = {}
        for key in ordered:
            sprite = sources[key]["color"]
            if sprite.width + 2 * PADDING > width:
                break
            if x + sprite.width + PADDING > width:
                x = PADDING
                y += row_height + PADDING
                row_height = 0
            placements[key] = (x, y)
            x += sprite.width + PADDING
            row_height = max(row_height, sprite.height)
        if len(placements) != len(sources):
            continue
        height = 1 << (y + row_height + PADDING - 1).bit_length()
        if height <= max_dimension:
            choices.append((width * height, width, height, placements))
    require(bool(choices), f"Overlay sprites do not fit within {max_dimension}px atlas limit")
    _, width, height, placements = min(choices, key=lambda item: (item[0], item[1]))
    return width, height, placements


def frame_box(frame: dict, height: int) -> tuple[int, int, int, int]:
    rect = frame["rect"]
    return (rect["x"], height - rect["y"] - rect["h"],
            rect["x"] + rect["w"], height - rect["y"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", type=Path, required=True,
                        help="mounted-carry-* directory containing carry-overlay.json (608 sources)")
    parser.add_argument("--output", type=Path, required=True,
                        help="New directory under output/sh2-hobilar/candidates")
    parser.add_argument("--max-dimension", type=int, choices=(4096, 8192, 16384), default=8192)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    overlay, output = args.overlay.resolve(), args.output.resolve()
    require(overlay.is_dir(), "Carry overlay directory missing")
    require(output.is_relative_to(CANDIDATES.resolve()) and output != CANDIDATES.resolve() and
            not output.exists() and output != FROZEN_BASE.resolve() and
            not overlay.is_relative_to(output),
            "Output must be a fresh directory inside Hobilar candidates")
    base_atlas, base_validation, by_key, carry_keys = validated_base()
    manifest, replacements = load_overlay(overlay, by_key, carry_keys)
    sources = base_sources(by_key)
    preserved_pixel_hashes = {key: (pixel_sha(item["color"]), pixel_sha(item["mask"]))
                             for key, item in sources.items() if key not in carry_keys}
    sources.update(replacements)
    width, height, places = choose_layout(sources, args.max_dimension)
    report = {
        "schema": "hobilar-knight-atlas-pack-v1", "nativeFrames": 2080,
        "uniqueDirectRenders": 944, "atlasSize": [width, height], "pixelsPerUnit": PPU,
        "jobSha256": JOB_SHA,
        "targetPlanSha256": base_validation["targetPlanSha256"],
        "nativeAliasesSha256": base_validation["nativeAliasesSha256"],
        "fullTargetValidation": {"uniqueRendersChecked": 944,
                                 "nativeAliasesChecked": 2080,
                                 "mode": "336 frozen attack/death sources plus 608 validated carry sources"},
        "carryOverlayValidation": {
            "schema": "hobilar-knight-carry-overlay-validation-v1",
            "baseAtlasSha256": BASE_SHAS["atlas.png"],
            "baseMaskSha256": BASE_SHAS["atlas_m.png"],
            "baseJsonSha256": BASE_SHAS["atlas.json"],
            "overlayManifestSha256": sha256(overlay / "carry-overlay.json"),
            "carrySourcesChecked": 608, "carryAliasesChecked": 1408,
            "preservedSourcesAttackDeath": 336, "preservedAliasesAttackDeath": 672,
            "carryTeamPixels": sum(entry["teamPixels"] for entry in replacements.values()),
            "preservedDecodedPixelSha256": hashlib.sha256(json.dumps(preserved_pixel_hashes,
                sort_keys=True).encode("utf-8")).hexdigest(),
        },
    }
    if args.audit_only:
        print(json.dumps({**report, "mode": "audit-only; no files written"}, indent=2))
        return
    output.mkdir(parents=True)
    atlas, mask_atlas = Image.new("RGBA", (width, height)), Image.new("RGBA", (width, height))
    for key, item in sources.items():
        atlas.paste(item["color"], places[key])
        mask_atlas.paste(item["mask"], places[key])
    frames = []
    for old in base_atlas["frames"]:
        key = old["sourceKey"]
        sprite = sources[key]["color"]
        x, top = places[key]
        frame = {**old, "rect": {"x": x, "y": height - top - sprite.height,
                                 "w": sprite.width, "h": sprite.height}}
        if key in carry_keys:
            pivot = sources[key]["pivot"]
            frame["pivot"] = {"x": pivot[0], "y": pivot[1]}
        frames.append(frame)
    atlas_path, mask_path = output / "atlas.png", output / "atlas_m.png"
    atlas.save(atlas_path)
    mask_atlas.save(mask_path)
    atlas.close()
    mask_atlas.close()
    atlas_json = {**base_atlas, "frames": frames,
                  "carryOverlay": {"schema": "hobilar-knight-carry-overlay-v1",
                                  "manifestSha256": report["carryOverlayValidation"]["overlayManifestSha256"],
                                  "baseAtlasSha256": BASE_SHAS["atlas.png"]}}
    json_path = output / "atlas.json"
    json_path.write_text(json.dumps(atlas_json, indent=2) + "\n", encoding="utf-8")
    with Image.open(atlas_path) as written_color, Image.open(mask_path) as written_mask:
        require(written_color.size == written_mask.size == (width, height),
                "Repacked atlas dimensions differ")
        for old, new in zip(base_atlas["frames"], frames, strict=True):
            key = old["sourceKey"]
            require(old["name"] == new["name"] and old["sourceKey"] == new["sourceKey"] and
                    old["pixelsPerUnit"] == new["pixelsPerUnit"] == PPU,
                    f"{old['name']}: native mapping or PPU changed")
            if key not in carry_keys:
                require(old["pivot"] == new["pivot"], f"{old['name']}: attack/death pivot changed")
            color_crop = written_color.crop(frame_box(new, height))
            mask_crop = written_mask.crop(frame_box(new, height))
            require(pixel_sha(color_crop) == pixel_sha(sources[key]["color"]) and
                    pixel_sha(mask_crop) == pixel_sha(sources[key]["mask"]),
                    f"{old['name']}: decoded atlas pixels changed")
    require(sum(is_carry_key(frame["sourceKey"]) for frame in frames) == 1408 and
            len({frame["name"] for frame in frames}) == 2080,
            "Repacked native frame set differs")
    report["atlasSha256"] = sha256(atlas_path)
    report["maskSha256"] = sha256(mask_path)
    report["atlasJsonSha256"] = sha256(json_path)
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
