"""Pack a complete, validated Hobilar Knight target candidate into local atlases.

This is offline packaging only. It refuses partial smoke aliases, verifies each
direct-render image and mask, and never installs or launches the game. Exact-
pose aliases share atlas rectangles but retain all 2,080 native sprite names.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image


EXPECTED_SLOTS = 2080
EXPECTED_UNIQUE = 944
PADDING = 2


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verified_file(root: Path, entry: dict, label: str) -> Path:
    path = (root / entry["file"]).resolve()
    require(path.is_relative_to(root) and path.is_file(), f"{label}: missing or outside candidate")
    require(sha256(path) == entry["sha256"], f"{label}: SHA-256 mismatch")
    return path


def choose_layout(sizes: dict[str, tuple[int, int]], max_size: int) -> tuple[int, int, dict]:
    ordered = sorted(sizes, key=lambda key: (-sizes[key][1], -sizes[key][0], key))
    choices = []
    for width in (2048, 4096, 8192, 16384):
        if width > max_size:
            continue
        x = y = PADDING
        row_height = 0
        placements = {}
        for key in ordered:
            image_width, image_height = sizes[key]
            if image_width + 2 * PADDING > width:
                break
            if x + image_width + PADDING > width:
                x = PADDING
                y += row_height + PADDING
                row_height = 0
            placements[key] = (x, y)
            x += image_width + PADDING
            row_height = max(row_height, image_height)
        if len(placements) != len(sizes):
            continue
        needed_height = y + row_height + PADDING
        height = 1 << (needed_height - 1).bit_length()
        if height <= max_size:
            choices.append((width * height, width, height, placements))
    require(bool(choices), f"944 mounted sprites do not fit in one atlas within {max_size}px")
    _, width, height, placements = min(choices, key=lambda item: (item[0], item[1]))
    return width, height, placements


def validate_inputs(candidate: Path) -> tuple[dict, dict, dict, dict]:
    job_path = candidate / "job.json"
    aliases_path = candidate / "native-aliases.json"
    require(job_path.is_file() and aliases_path.is_file(),
            "A complete target job and native-aliases.json are required")
    job, manifest = read_json(job_path), read_json(aliases_path)
    require(job.get("schema") == "hobilar-knight-target-job-v1" and job.get("mode") == "full" and
            bool(job.get("fullArtQaSha256")),
            "Only a full target job may be packed")
    require(manifest.get("schema") == "hobilar-knight-native-aliases-v1" and
            manifest.get("status") == "complete" and manifest.get("packable") is True,
            "Partial smoke alias manifests cannot be packed")
    require(manifest.get("jobSha256") == sha256(job_path), "Alias manifest job SHA differs")
    plan_path = Path(job["plan"]).resolve()
    plan_digest = sha256(plan_path)
    require(manifest.get("targetPlanSha256") == plan_digest and
            job["sourceHashes"]["plan"]["sha256"] == plan_digest,
            "Alias/job target plan SHA differs")
    plan = read_json(plan_path)
    require(plan.get("schema") == "hobilar-knight-target-plan-v1" and
            plan.get("targetCount") == EXPECTED_SLOTS and
            plan.get("uniqueDirectRenderCount") == EXPECTED_UNIQUE,
            "Target plan count or schema differs")
    ppu = job["settings"]["pixelsPerUnit"]
    require(isinstance(ppu, (int, float)) and math.isfinite(ppu) and ppu > 0 and
            ppu == plan["camera"]["candidatePixelsPerUnit"],
            "Knight atlas pixels-per-unit differs from the target plan")
    rows = manifest["aliases"]
    require(len(rows) == manifest.get("nativeSlotCount") == EXPECTED_SLOTS and
            manifest.get("uniqueRenderCount") == EXPECTED_UNIQUE and
            manifest.get("uniqueRendersPresent") == EXPECTED_UNIQUE and
            manifest.get("renderedNativeSlots") == EXPECTED_SLOTS,
            "Alias manifest has missing native names or direct renders")
    records = {record["sprite"]: record for record in plan["records"]}
    require(len(records) == EXPECTED_SLOTS and
            {row["sprite"] for row in rows} == set(records),
            "Atlas aliases do not exactly match the native Knight target names")
    unique = {}
    for row in rows:
        sprite = row["sprite"]
        record = records[sprite]
        require(row["status"] == "rendered" and
                all(row[field] == record[field] for field in
                    ("nativeIndex", "suffix", "nativeBlock", "nativeFacing",
                     "donorDirection", "donorClip", "renderKey",
                     "targetPhaseFraction", "sourceFrames")),
                f"{sprite}: alias differs from exact target plan")
        key = row["renderKey"]
        color_path = verified_file(candidate, row["color"], f"{sprite} color")
        mask_path = verified_file(candidate, row["mask"], f"{sprite} mask")
        meta_path = verified_file(candidate, row["finishedMeta"], f"{sprite} metadata")
        require(color_path.is_relative_to(candidate / "finished") and
                mask_path.is_relative_to(candidate / "finished") and
                meta_path.is_relative_to(candidate / "finished"),
                f"{sprite}: output lies outside finished target directory")
        if key in unique:
            previous = unique[key]
            require((color_path, mask_path, meta_path, row["croppedPivotBottomOrigin"]) ==
                    (previous["color"], previous["mask"], previous["metaPath"], previous["pivot"]),
                    f"{sprite}: exact-pose aliases point to different images or pivots")
            require(sprite in previous["nativeAliases"],
                    f"{sprite}: finished pose does not declare this native alias")
            continue
        meta = read_json(meta_path)
        require(meta.get("schema") == "hobilar-knight-target-finished-v1" and
                meta.get("renderKey") == key and
                meta.get("renderMethod") == "direct_donor_rig_evaluation" and
                meta.get("jobSha256") == manifest["jobSha256"] and
                sprite in meta.get("nativeAliases", []) and
                meta.get("targetPhaseFraction") == row["targetPhaseFraction"] and
                meta.get("sourceFrames") == row["sourceFrames"] and
                meta.get("outputs", {}).get("color", {}).get("sha256") == row["color"]["sha256"] and
                meta.get("outputs", {}).get("mask", {}).get("sha256") == row["mask"]["sha256"] and
                meta.get("croppedPivotBottomOrigin") == row["croppedPivotBottomOrigin"],
                f"{sprite}: finished metadata differs from alias")
        pivot = row["croppedPivotBottomOrigin"]
        require(len(pivot) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) and
                                        0 <= v <= 1 for v in pivot),
                f"{sprite}: invalid cropped pivot")
        with Image.open(color_path) as color_source, Image.open(mask_path) as mask_source:
            color = color_source.convert("RGBA")
            mask = mask_source.convert("RGBA")
            require(color.size == mask.size and
                    color.getchannel("A").tobytes() == mask.getchannel("A").tobytes(),
                    f"{sprite}: beauty/mask alpha differs")
            require(color.getchannel("A").getbbox() is not None and
                    mask.getchannel("B").getextrema()[1] == 0,
                    f"{sprite}: empty sprite or nonzero mask B")
            size = color.size
        unique[key] = {"color": color_path, "mask": mask_path,
                       "metaPath": meta_path, "pivot": pivot, "size": size,
                       "nativeAliases": meta["nativeAliases"]}
    require(len(unique) == EXPECTED_UNIQUE, "Unique exact-pose render count changed")
    require(sum(row["suffix"] == "x" for row in rows) == 512,
            "Native movement x-frame coverage changed")
    return job, manifest, plan, unique


def run_full_target_validation(candidate: Path) -> dict:
    validator = Path(__file__).with_name("validate-hobilar-knight-target.py")
    try:
        result = subprocess.run(
            [sys.executable, str(validator), str(candidate)],
            check=True, capture_output=True, text=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "no diagnostic output").strip()
        raise ValueError(f"Full Hobilar target validation failed: {detail[-2000:]}") from exc
    report = json.loads(result.stdout)
    require(report.get("status") == "pass" and report.get("mode") == "full" and
            report.get("complete") is True and
            report.get("uniqueRendersChecked") == EXPECTED_UNIQUE and
            report.get("nativeAliasesChecked") == EXPECTED_SLOTS,
            "Full target mask, shadow and source validation did not pass")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-dimension", type=int, choices=(4096, 8192, 16384), default=8192)
    parser.add_argument("--audit-only", action="store_true", help="Validate input and layout without writing")
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    output = opt.output.resolve()
    output_root = (Path(__file__).resolve().parents[1] / "output/sh2-hobilar/candidates").resolve()
    require(output.is_relative_to(output_root) and output != output_root,
            f"Atlas output must be a fresh directory under {output_root}")
    require(not output.exists(), f"Refusing to overwrite atlas directory: {output}")
    job, aliases, plan, unique = validate_inputs(candidate)
    target_validation = run_full_target_validation(candidate)
    sizes = {key: item["size"] for key, item in unique.items()}
    width, height, placements = choose_layout(sizes, opt.max_dimension)
    result = {"schema": "hobilar-knight-atlas-pack-v1", "nativeFrames": EXPECTED_SLOTS,
              "uniqueDirectRenders": EXPECTED_UNIQUE, "atlasSize": [width, height],
              "pixelsPerUnit": job["settings"]["pixelsPerUnit"],
              "jobSha256": aliases["jobSha256"],
              "targetPlanSha256": aliases["targetPlanSha256"],
              "nativeAliasesSha256": sha256(candidate / "native-aliases.json"),
              "fullTargetValidation": {
                  "uniqueRendersChecked": target_validation["uniqueRendersChecked"],
                  "nativeAliasesChecked": target_validation["nativeAliasesChecked"],
                  "teamPixelsTotal": target_validation["teamPixelsTotal"],
                  "shadowOnlyPixelsTotal": target_validation["shadowOnlyPixelsTotal"],
              }}
    if opt.audit_only:
        print(json.dumps({**result, "mode": "audit-only; no files written"}, indent=2))
        return
    output.mkdir(parents=True)
    atlas = Image.new("RGBA", (width, height))
    atlas_mask = Image.new("RGBA", (width, height))
    for key, item in unique.items():
        x, top = placements[key]
        with Image.open(item["color"]) as color, Image.open(item["mask"]) as mask:
            atlas.paste(color.convert("RGBA"), (x, top))
            atlas_mask.paste(mask.convert("RGBA"), (x, top))
    frames = []
    for row in aliases["aliases"]:
        key = row["renderKey"]
        x, top = placements[key]
        image_width, image_height = unique[key]["size"]
        frames.append({"name": row["sprite"], "sourceKey": key,
                       "rect": {"x": x, "y": height - top - image_height,
                                "w": image_width, "h": image_height},
                       "pivot": {"x": row["croppedPivotBottomOrigin"][0],
                                 "y": row["croppedPivotBottomOrigin"][1]},
                       "pixelsPerUnit": job["settings"]["pixelsPerUnit"]})
    atlas_path, mask_path = output / "atlas.png", output / "atlas_m.png"
    atlas.save(atlas_path)
    atlas_mask.save(mask_path)
    atlas_json = {"pixelsPerUnit": job["settings"]["pixelsPerUnit"],
                  "provisional": True, "nativeMappingProvided": True,
                  "sourceJobSha256": aliases["jobSha256"],
                  "sourceAliasSha256": result["nativeAliasesSha256"],
                  "frames": frames}
    (output / "atlas.json").write_text(json.dumps(atlas_json, indent=2) + "\n", encoding="utf-8")
    result["atlasSha256"] = sha256(atlas_path)
    result["maskSha256"] = sha256(mask_path)
    result["atlasJsonSha256"] = sha256(output / "atlas.json")
    (output / "validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
