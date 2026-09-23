"""Derive a Hobilar-only world-scale QA atlas without changing beauty pixels.

The private sprite runtime passes every frame's pixelsPerUnit to Unity Sprite.Create.
Changing both the root and per-frame values enlarges the sprite around its existing
ground pivot. The colour atlas, team-mask selection/alpha, rectangles and action
mappings stay exact; the mask's G terrain-cutaway gradient is recomputed for PPU.
The output is a NEW candidate directory. Never edit the approved input in place.
"""

import argparse
import copy
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923"
GREEN_INTERCEPT = 189.84
GREEN_SLOPE_NATIVE_64 = 2.23457


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def derive_mask(source: Path, target: Path, frames: list[dict], source_ppu: float,
                target_ppu: float) -> tuple[int, int]:
    original = Image.open(source).convert("RGBA")
    adjusted = original.copy()
    atlas_height = original.height
    # Exact native aliases share one packed rectangle and one ground pivot.
    unique: dict[tuple[int, int, int, int], tuple[float, float]] = {}
    for frame in frames:
        rect = frame["rect"]
        key = (rect["x"], rect["y"], rect["w"], rect["h"])
        pivot = (frame["pivot"]["x"], frame["pivot"]["y"])
        if key in unique and unique[key] != pivot:
            raise ValueError(f"Atlas aliases disagree on pivot for rectangle {key}")
        unique[key] = pivot
    if len(unique) != 944:
        raise ValueError(f"Expected 944 unique rendered rectangles, found {len(unique)}")

    changed = 0
    for (x, y, w, h), pivot in unique.items():
        box = (x, atlas_height - y - h, x + w, atlas_height - y)
        rgba = np.asarray(original.crop(box), dtype=np.uint8).copy()
        visible = rgba[:, :, 3] > 0
        ground_y = (1.0 - pivot[1]) * h
        rows = np.arange(h, dtype=np.float32)[:, None]
        old_g = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_NATIVE_64 * 64 / source_ppu *
                                (rows - ground_y)), 0, 255).astype(np.uint8)
        new_g = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_NATIVE_64 * 64 / target_ppu *
                                (rows - ground_y)), 0, 255).astype(np.uint8)
        if not np.array_equal(rgba[:, :, 1][visible],
                              np.broadcast_to(old_g, (h, w))[visible]):
            raise ValueError(f"Original cutaway gradient differs from the frozen recipe at {box}")
        changed += int(np.count_nonzero(visible & (rgba[:, :, 1] != new_g)))
        rgba[:, :, 1][visible] = np.broadcast_to(new_g, (h, w))[visible]
        adjusted.paste(Image.fromarray(rgba, "RGBA"), box)
    adjusted.save(target, optimize=True)
    # A scale edit may touch only the shader's G cutaway channel.
    before = np.asarray(original, dtype=np.uint8)
    after = np.asarray(Image.open(target).convert("RGBA"), dtype=np.uint8)
    if not np.array_equal(before[:, :, (0, 2, 3)], after[:, :, (0, 2, 3)]):
        raise AssertionError("Scale candidate changed mask team selection, blue or alpha")
    if int(np.count_nonzero(before[:, :, 1] != after[:, :, 1])) != changed:
        raise AssertionError("Cutaway G changed outside the validated visible frame pixels")
    return len(unique), changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-ppu", type=float, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve()
    if not 64.0 <= args.target_ppu < 82.0:
        parser.error("Hobilar QA scale must enlarge from PPU82 within the native PPU64..81.999 range")
    if source == output or source in output.parents or output in source.parents:
        parser.error("Source and output must be distinct, non-nested directories")
    if output.exists():
        parser.error(f"Refusing to overwrite existing candidate: {output}")

    source_json = source / "atlas.json"
    source_validation = source / "validation.json"
    atlas = json.loads(source_json.read_text(encoding="utf-8"))
    validation = json.loads(source_validation.read_text(encoding="utf-8"))
    frames = atlas.get("frames", [])
    if (validation.get("schema") != "hobilar-knight-atlas-pack-v1"
            or validation.get("nativeFrames") != 2080
            or validation.get("uniqueDirectRenders") != 944
            or len(frames) != 2080
            or atlas.get("pixelsPerUnit") != 82.0
            or validation.get("pixelsPerUnit") != 82.0):
        raise ValueError("Source is not the fully validated v2 2,080-slot PPU82 Hobilar atlas")
    names = [frame.get("name") for frame in frames]
    if len(set(names)) != 2080 or any(frame.get("pixelsPerUnit") != 82.0 for frame in frames):
        raise ValueError("Source frame names or per-frame PPU differ from the frozen v2 atlas")
    expected_hashes = {
        "atlas.json": validation["atlasJsonSha256"],
        "atlas.png": validation["atlasSha256"],
        "atlas_m.png": validation["maskSha256"],
    }
    for name, expected in expected_hashes.items():
        if sha256(source / name).lower() != expected.lower():
            raise ValueError(f"Source {name} differs from its packer validation hash")

    candidate = copy.deepcopy(atlas)
    candidate["pixelsPerUnit"] = args.target_ppu
    for frame in candidate["frames"]:
        frame["pixelsPerUnit"] = args.target_ppu
    # Validate the metadata-only edit before writing any candidate files.
    baseline = copy.deepcopy(candidate)
    baseline["pixelsPerUnit"] = 82.0
    for frame in baseline["frames"]:
        frame["pixelsPerUnit"] = 82.0
    if baseline != atlas:
        raise AssertionError("Scale candidate changed more than PPU metadata")

    output.mkdir(parents=True)
    shutil.copy2(source / "atlas.png", output / "atlas.png")
    if sha256(output / "atlas.png") != sha256(source / "atlas.png"):
        raise AssertionError("Copied colour atlas changed")
    unique_frames, cutaway_pixels = derive_mask(
        source / "atlas_m.png", output / "atlas_m.png", frames, 82.0, args.target_ppu)
    write_json(output / "atlas.json", candidate)
    derived_validation = copy.deepcopy(validation)
    derived_validation["pixelsPerUnit"] = args.target_ppu
    derived_validation["atlasJsonSha256"] = sha256(output / "atlas.json")
    derived_validation["maskSha256"] = sha256(output / "atlas_m.png")
    derived_validation["derivation"] = {
        "issue": "UNIT-05h",
        "method": "PPU plus G-channel terrain cutaway; colour and team R/B/A byte-identical",
        "sourceAtlasJsonSha256": sha256(source_json),
        "sourceMaskSha256": sha256(source / "atlas_m.png"),
        "sourceValidationSha256": sha256(source_validation),
        "sourcePixelsPerUnit": 82.0,
        "targetPixelsPerUnit": args.target_ppu,
        "worldSizeMultiplier": 82.0 / args.target_ppu,
        "uniqueFramesChecked": unique_frames,
        "cutawayPixelsChanged": cutaway_pixels,
        "sourcePath": str(source),
    }
    write_json(output / "validation.json", derived_validation)
    if (sha256(output / "atlas.png") != validation["atlasSha256"]
            or sha256(output / "atlas_m.png") != derived_validation["maskSha256"]
            or sha256(output / "atlas.json") != derived_validation["atlasJsonSha256"]):
        raise AssertionError("Derived atlas failed its final hash audit")
    print(json.dumps({
        "output": str(output),
        "frames": len(candidate["frames"]),
        "sourcePpu": 82.0,
        "targetPpu": args.target_ppu,
        "worldSizeMultiplier": 82.0 / args.target_ppu,
        "atlasJsonSha256": derived_validation["atlasJsonSha256"],
        "colourAtlasUnchanged": True,
        "teamSelectionAndAlphaUnchanged": True,
        "cutawayPixelsChanged": cutaway_pixels,
    }, indent=2))


if __name__ == "__main__":
    main()
