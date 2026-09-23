"""Derive 96 Hobilar idle sources with only the moved pennant pixels changed.

On each common 512px source canvas, keep the candidate RGBA inside the union
of old/new projected flag bounds plus four pixels; restore the approved 0.8.13
RGBA everywhere else. Copy the candidate team mask and raw render checkpoints
unchanged. Write a *new* installer-compatible finished overlay and audit it.
The input overlays and installed game are never modified.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = (ROOT / "output/sh2-hobilar").resolve()
PAD = 4


def module(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {file}")
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


scope = module("hobilar_idle_scope_audit", "audit-hobilar-idle-side-scope.py")
packer = module("hobilar_idle_atlas_packer", "pack-hobilar-idle-overlay.py")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def copied_path(source_root: Path, entry: dict, dest_root: Path) -> Path:
    relative = Path(entry["file"].replace("\\", "/"))
    source = scope.checked_file(source_root, entry, str(relative))
    target = dest_root / relative
    require(target.resolve().is_relative_to(dest_root.resolve()),
            f"Output path escapes derived overlay: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    require(scope.sha256(target) == entry["sha256"],
            f"Copied file SHA differs: {relative}")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True,
                        help="Approved installed-0.8.13 idle source overlay")
    parser.add_argument("--candidate", type=Path, required=True,
                        help="Finished opposite-wood-side 96-source overlay")
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh idle-spear-overlay-* directory under output/sh2-hobilar")
    args = parser.parse_args()
    baseline = scope.load_overlay(args.baseline)
    candidate = scope.load_overlay(args.candidate)
    output = args.output.resolve()
    require(output.is_relative_to(OUTPUT_ROOT) and output != OUTPUT_ROOT and
            output.name.startswith("idle-spear-overlay-") and not output.exists() and
            output != baseline["root"] and output != candidate["root"] and
            not output.is_relative_to(baseline["root"]) and
            not output.is_relative_to(candidate["root"]) and
            not baseline["root"].is_relative_to(output) and
            not candidate["root"].is_relative_to(output),
            "Output must be a fresh idle-spear-overlay-* folder under output/sh2-hobilar")

    # The existing packer validates hashes, PPU, all 96 source keys, team masks,
    # cutaway G, alias mapping, and pivots before any derived file is created.
    _, _, by_key, idle = packer.validated_base()
    packer.load_overlay(baseline["root"], by_key, idle)
    packer.load_overlay(candidate["root"], by_key, idle)
    preflight = scope.compare(baseline, candidate, PAD)
    require(preflight["sources"] == 96 and
            preflight["totals"]["colorChangedInsideFlag"] > 0 and
            preflight["totals"]["maskChangedOutsideFlag"] == 0 and
            preflight["totals"]["colorOutsideAlphaChanged"] == 0 and
            preflight["shadowHashesEqual"] and preflight["originalPivotsEqual"],
            "Candidate changes more than pennant color or changes pivots/shadows")

    output.mkdir(parents=True)
    # The derived overlay remains self-contained. These files are byte-for-byte
    # copies of candidate render evidence; none is changed in place.
    shutil.copytree(candidate["root"] / "raw", output / "raw")
    shutil.copyfile(candidate["root"] / "manifest.json", output / "manifest.json")
    for field in ("contactSheet", "flagContactCloseup", "flagSilhouetteCloseup",
                  "flagTeamCloseup"):
        name = candidate["raw"].get(field)
        if name:
            source = (candidate["root"] / name).resolve()
            require(source.is_relative_to(candidate["root"]) and source.is_file(),
                    f"Missing candidate review art: {field}")
            target = (output / name).resolve()
            require(target.is_relative_to(output), f"Review art path escapes output: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    for child in ("color", "mask", "meta"):
        (output / "finished" / child).mkdir(parents=True)

    derived_manifest = copy.deepcopy(candidate["manifest"])
    derived_manifest["status"] = (
        "finished offline idle-only flag-side art; approved 0.8.13 outside flag; no game install")
    derived_manifest["derivedFlagOnly"] = {
        "schema": "hobilar-idle-flag-only-composite-v1",
        "baselineOverlayManifestSha256": scope.sha256(baseline["root"] / "idle-overlay.json"),
        "candidateOverlayManifestSha256": scope.sha256(candidate["root"] / "idle-overlay.json"),
        "baselineRawManifestSha256": scope.sha256(baseline["root"] / "manifest.json"),
        "candidateRawManifestSha256": scope.sha256(candidate["root"] / "manifest.json"),
        "projectedPennantPaddingPixels": PAD,
        "outsidePennantSource": "approved 0.8.13 finished color",
        "insidePennantSource": "opposite-wood-side finished color",
        "teamMaskSource": "unchanged opposite-wood-side finished mask",
    }
    keyed_entries = {entry["sourceKey"]: entry for entry in derived_manifest["sources"]}
    changed_inside = 0
    for key in sorted(idle):
        old_color, old_meta = scope.full_canvas(baseline, key, "color")
        new_color, new_meta = scope.full_canvas(candidate, key, "color")
        new_mask, _ = scope.full_canvas(candidate, key, "mask")
        region = scope.flag_region(baseline, candidate, key, PAD)
        require(scope.validate_pivot(old_meta, key) == scope.validate_pivot(new_meta, key),
                f"{key}: approved and candidate pivots differ")
        require(np.array_equal(old_color[:, :, 3][~region], new_color[:, :, 3][~region]) and
                np.array_equal(new_color[:, :, 3], new_mask[:, :, 3]),
                f"{key}: candidate geometry or mask alpha differs outside flag")
        composed = old_color.copy()
        composed[region] = new_color[region]
        require(np.array_equal(composed[:, :, 3], new_mask[:, :, 3]) and
                np.array_equal(composed[~region], old_color[~region]) and
                np.array_equal(composed[region], new_color[region]),
                f"{key}: flag-only color composition did not preserve source pixels")
        image = Image.fromarray(composed, "RGBA")
        bounds = image.getchannel("A").getbbox()
        require(bounds is not None and list(bounds) == new_meta["cropBoundsTopOrigin"] and
                bounds[0] > 0 and bounds[1] > 0 and bounds[2] < 512 and bounds[3] < 512,
                f"{key}: composed crop differs from validated candidate crop")
        entry = keyed_entries[key]
        color_relative = Path(entry["color"]["file"].replace("\\", "/"))
        color_path = output / color_relative
        color_path.parent.mkdir(parents=True, exist_ok=True)
        image.crop(bounds).save(color_path, format="PNG")
        color_sha = scope.sha256(color_path)
        mask_path = copied_path(candidate["root"], entry["mask"], output)
        with Image.open(mask_path) as saved_mask, Image.open(color_path) as saved_color:
            saved_mask_pixels = np.asarray(saved_mask.convert("RGBA"))
            saved_color_pixels = np.asarray(saved_color.convert("RGBA"))
        require(np.array_equal(saved_mask_pixels[:, :, 3], saved_color_pixels[:, :, 3]) and
                np.array_equal(saved_color_pixels, np.asarray(image.crop(bounds))),
                f"{key}: saved color pixels or color/team alpha differ")

        meta = copy.deepcopy(new_meta)
        original = scope.validate_pivot(new_meta, key)
        crop_width, crop_height = bounds[2] - bounds[0], bounds[3] - bounds[1]
        meta["cropBoundsTopOrigin"] = list(bounds)
        meta["cropSize"] = [crop_width, crop_height]
        meta["croppedPivotBottomOrigin"] = [
            (original[0] * 512 - bounds[0]) / crop_width,
            (original[1] * 512 - (512 - bounds[3])) / crop_height,
        ]
        meta["teamPixels"] = int(np.count_nonzero(new_mask[:, :, 0]))
        meta["outputs"]["color"]["sha256"] = color_sha
        meta["outputs"]["mask"]["sha256"] = entry["mask"]["sha256"]
        meta["derivedFlagOnly"] = {
            "schema": "hobilar-idle-flag-only-source-v1",
            "baselineColorSha256": baseline["entries"][key]["color"]["sha256"],
            "candidateColorSha256": candidate["entries"][key]["color"]["sha256"],
            "projectedPennantPaddingPixels": PAD,
            "pennantRegionPixels": int(np.count_nonzero(region)),
            "outsidePennantColorPixelChanges": 0,
        }
        meta_relative = Path(entry["meta"]["file"].replace("\\", "/"))
        meta_path = output / meta_relative
        write_json(meta_path, meta)
        entry["color"]["sha256"] = color_sha
        entry["meta"]["sha256"] = scope.sha256(meta_path)
        changed_inside += int(np.count_nonzero(np.any(
            composed[region] != old_color[region], axis=1)))

    require(changed_inside > 0, "Derived pennant did not change any approved color pixels")
    write_json(output / "idle-overlay.json", derived_manifest)
    packer.load_overlay(output, by_key, idle)
    final = scope.compare(baseline, scope.load_overlay(output), PAD)
    require(final["status"] == "PASS" and
            final["totals"]["colorChangedOutsideFlag"] == 0 and
            final["totals"]["maskChangedOutsideFlag"] == 0,
            "Derived overlay failed strict flag-only pixel audit")
    print(json.dumps({"derivedOverlay": str(output), "sources": len(idle),
                      "colorChangedInsideFlag": final["totals"]["colorChangedInsideFlag"],
                      "colorChangedOutsideFlag": final["totals"]["colorChangedOutsideFlag"],
                      "maskChangedOutsideFlag": final["totals"]["maskChangedOutsideFlag"],
                      "shadowHashesEqual": final["shadowHashesEqual"],
                      "originalPivotsEqual": final["originalPivotsEqual"]}, indent=2))


if __name__ == "__main__":
    main()
