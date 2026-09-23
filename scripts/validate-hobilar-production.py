"""Independently audit a resumable Hobilar semantic sprite candidate.

This checks the rendered PNGs, the raw pass, frame metadata, action manifests,
source hashes and ground pivots. It does not pack an atlas or launch the game.
Use --allow-partial while an action is still rendering; a complete audit requires
all 1,960 planned frames and the final semantic manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


GREEN_INTERCEPT = 189.84
GREEN_SLOPE_AT_PPU64 = 2.23457
SHADOW_MAX_ALPHA = 149


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def checked_file(root: Path, entry: dict, label: str) -> Path:
    path = (root / entry["file"]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise AssertionError(f"{label}: missing or outside candidate: {path}")
    actual = sha256(path)
    if actual != entry["sha256"]:
        raise AssertionError(f"{label}: SHA-256 mismatch: {path}")
    return path


def validate_frame(frame: dict, candidate: Path, job_sha: str,
                   ppu: float) -> dict:
    key = frame["key"]
    raw_root, finished_root = candidate / "raw", candidate / "finished"
    raw_meta_path = raw_root / "meta" / f"{key}.json"
    finished_meta_path = finished_root / "meta" / f"{key}.json"
    raw_meta, final_meta = read_json(raw_meta_path), read_json(finished_meta_path)
    for label, meta in (("raw", raw_meta), ("finished", final_meta)):
        if meta.get("key") != key or meta.get("jobSha256") != job_sha:
            raise AssertionError(f"{key}: wrong {label} job/frame identity")
        if (meta.get("action"), meta.get("direction"), meta.get("sampleIndex")) != (
            frame["action"], frame["direction"], frame["sampleIndex"]
        ):
            raise AssertionError(f"{key}: wrong {label} action/direction/sample")
        if meta.get("sourceFrames") != frame["sourceFrames"]:
            raise AssertionError(f"{key}: {label} donor frame mapping differs from plan")
    if final_meta.get("rawMetaSha256") != sha256(raw_meta_path):
        raise AssertionError(f"{key}: finished frame does not match raw checkpoint")
    if raw_meta.get("shadowGroups") != ["rider", "horse", "shield"] or \
       final_meta.get("shadowGroups") != ["rider", "horse", "shield"]:
        raise AssertionError(f"{key}: lance/pennant entered the compact shadow")
    if final_meta.get("shadowAlphaMax", 256) > SHADOW_MAX_ALPHA:
        raise AssertionError(f"{key}: shadow is too opaque")

    raw_paths = {name: checked_file(raw_root, item, f"{key} raw {name}")
                 for name, item in raw_meta["outputs"].items()}
    final_paths = {name: checked_file(finished_root, item, f"{key} final {name}")
                   for name, item in final_meta["outputs"].items()}
    if set(raw_paths) != {"color", "mask", "shadow"} or set(final_paths) != {"color", "mask"}:
        raise AssertionError(f"{key}: wrong raw/finished output set")
    shadow = read_json(raw_paths["shadow"])
    if shadow.get("groups") != ["rider", "horse", "shield"] or \
       len(shadow.get("triangles", [])) != raw_meta["shadowTriangleCount"]:
        raise AssertionError(f"{key}: shadow geometry/checkpoint mismatch")

    raw_color = np.asarray(Image.open(raw_paths["color"]).convert("RGBA"), dtype=np.uint8)
    raw_mask = np.asarray(Image.open(raw_paths["mask"]).convert("RGBA"), dtype=np.uint8)
    color = np.asarray(Image.open(final_paths["color"]).convert("RGBA"), dtype=np.uint8)
    mask = np.asarray(Image.open(final_paths["mask"]).convert("RGBA"), dtype=np.uint8)
    if raw_color.shape != raw_mask.shape or not np.array_equal(raw_color[:, :, 3], raw_mask[:, :, 3]):
        raise AssertionError(f"{key}: raw beauty/mask alpha differ")
    if np.any(raw_mask[:, :, 1:3]):
        raise AssertionError(f"{key}: raw mask has nonzero G or B")
    if color.shape != mask.shape or not np.array_equal(color[:, :, 3], mask[:, :, 3]):
        raise AssertionError(f"{key}: finished beauty/mask alpha differ")
    if np.any(mask[:, :, 2]):
        raise AssertionError(f"{key}: finished mask B is nonzero")

    raw_h, raw_w = raw_color.shape[:2]
    x0, y0, x1, y1 = final_meta["cropBoundsTopOrigin"]
    if not (0 < x0 < x1 < raw_w and 0 < y0 < y1 < raw_h):
        raise AssertionError(f"{key}: cropped geometry touches the source canvas edge")
    if list(final_meta["sourceCanvas"]) != [raw_w, raw_h] or \
       list(final_meta["cropSize"]) != [x1 - x0, y1 - y0] or \
       color.shape[:2] != (y1 - y0, x1 - x0):
        raise AssertionError(f"{key}: source/crop dimensions disagree")
    source_crop = raw_color[y0:y1, x0:x1]
    mask_crop = raw_mask[y0:y1, x0:x1]
    opaque = source_crop[:, :, 3] == 255
    if np.any(opaque) and not np.array_equal(color[:, :, :3][opaque], source_crop[:, :, :3][opaque]):
        raise AssertionError(f"{key}: finishing changed fully opaque donor pixels")
    shadow_only = (source_crop[:, :, 3] == 0) & (color[:, :, 3] > 0)
    if not np.any(shadow_only):
        raise AssertionError(f"{key}: no shadow-only pixels")
    if np.any(color[:, :, :3][shadow_only]) or np.any(mask[:, :, 0][shadow_only]):
        raise AssertionError(f"{key}: shadow-only pixels are colored or team-tinted")
    if np.any(mask[:, :, 0] > mask_crop[:, :, 0]):
        raise AssertionError(f"{key}: finishing added team selection")
    if int(shadow_only.sum()) != final_meta["shadowOnlyPixels"] or \
       int(np.count_nonzero(mask[:, :, 0])) != final_meta["teamPixels"]:
        raise AssertionError(f"{key}: mask/shadow pixel counts disagree")

    original = final_meta["originalPivotBottomOrigin"]
    planned = frame["groundPivotBottomOriginNormalized"]
    raw_pivot = raw_meta["pivotBottomOrigin"]
    if any(abs(original[i] - planned[i]) > 1e-5 or abs(original[i] - raw_pivot[i]) > 1e-5
           for i in (0, 1)):
        raise AssertionError(f"{key}: ground pivot differs from plan/raw render")
    ground_y = (1 - original[1]) * raw_h
    derived_crop_pivot = [(original[0] * raw_w - x0) / (x1 - x0),
                          1 - (ground_y - y0) / (y1 - y0)]
    if any(abs(derived_crop_pivot[i] - final_meta["croppedPivotBottomOrigin"][i]) > 1e-6
           for i in (0, 1)) or not all(0 <= value <= 1 for value in derived_crop_pivot):
        raise AssertionError(f"{key}: crop shifted or excluded the ground pivot")
    visible = mask[:, :, 3] > 0
    expected_green = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_AT_PPU64 * 64 / ppu *
                                    (np.arange(y0, y1)[:, None] - ground_y)), 0, 255).astype(np.uint8)
    expected_green = np.broadcast_to(expected_green, mask[:, :, 1].shape)
    if not np.array_equal(mask[:, :, 1][visible], expected_green[visible]):
        raise AssertionError(f"{key}: native cutaway G gradient differs")
    expected_checks = {"alphaIdentical", "blueZero", "cutawayGreenCorrect",
                       "shadowUntinted", "pivotPreserved", "noCanvasClipping"}
    recorded_checks = final_meta.get("validated", {})
    if set(recorded_checks) != expected_checks or any(value is not True for value in recorded_checks.values()):
        raise AssertionError(f"{key}: finisher recorded an unvalidated invariant")
    return {"key": key, "teamPixels": final_meta["teamPixels"],
            "shadowOnlyPixels": final_meta["shadowOnlyPixels"],
            "size": [x1 - x0, y1 - y0]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--report", type=Path,
                        help="Optional fresh JSON report path; existing files are never replaced")
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = read_json(job_path)
    if job.get("schema") != "hobilar-production-job-v1" or not job.get("reviewGateSha256"):
        raise AssertionError("Candidate is not a gated Hobilar production job")
    job_sha = sha256(job_path)
    if sha256(Path(job["reviewGateFile"])) != job["reviewGateSha256"]:
        raise AssertionError("Review gate changed after job creation")
    for name, entry in job["sourceHashes"].items():
        if sha256(Path(entry["path"])) != entry["sha256"]:
            raise AssertionError(f"Frozen source changed: {name}")
    root = Path(__file__).resolve().parents[1]
    for name, expected in job["codeHashes"].items():
        if sha256(root / name) != expected:
            raise AssertionError(f"Frozen source code changed: {name}")
    plan = read_json(Path(job["plan"]))
    frames = plan["frames"]
    if plan.get("schema") != "hobilar-batch-plan-v1" or len(frames) != 1960 or \
       len({frame["key"] for frame in frames}) != len(frames):
        raise AssertionError("Batch plan is incomplete or has duplicate keys")
    expected_keys = {frame["key"] for frame in frames}
    actual_keys = {path.stem for path in (candidate / "finished/meta").glob("*.json")}
    if not actual_keys or actual_keys - expected_keys:
        raise AssertionError("No finished frames or unexpected finished frame keys")
    missing = expected_keys - actual_keys
    if missing and not opt.allow_partial:
        raise AssertionError(f"Incomplete semantic candidate: {len(missing)} missing frames")
    results = [validate_frame(frame, candidate, job_sha, job["settings"]["pixelsPerUnit"])
               for frame in frames if frame["key"] in actual_keys]
    for action in plan["actions"]:
        action_name = action["name"]
        action_frames = [frame["key"] for frame in frames if frame["action"] == action_name]
        manifest_path = candidate / "finished/actions" / f"{action_name}.json"
        if not manifest_path.is_file():
            if all(key in actual_keys for key in action_frames):
                raise AssertionError(f"Complete action has no manifest: {action_name}")
            continue
        manifest = read_json(manifest_path)
        if not all(key in actual_keys for key in action_frames):
            raise AssertionError(f"Action manifest exists before its frames are finished: {action_name}")
        if manifest.get("schema") != "hobilar-finished-action-v1" or \
           manifest.get("jobSha256") != job_sha or manifest.get("frames") != action_frames or \
           manifest.get("count") != len(action_frames) or manifest.get("allFramesValidated") is not True:
            raise AssertionError(f"Invalid action manifest: {action_name}")
    semantic_path = candidate / "semantic-manifest.json"
    if not missing:
        if not semantic_path.is_file():
            raise AssertionError("Finished frames lack semantic manifest")
        semantic = read_json(semantic_path)
        listed = [str(Path("finished/meta") / f"{frame['key']}.json") for frame in frames]
        if semantic.get("schema") != "hobilar-semantic-candidate-v1" or \
           semantic.get("jobSha256") != job_sha or semantic.get("frameCount") != len(frames) or \
           semantic.get("frames") != listed:
            raise AssertionError("Semantic manifest differs from the batch plan")
    report = {"status": "pass", "complete": not bool(missing),
              "checkedFrames": len(results), "plannedFrames": len(frames),
              "missingFrames": len(missing),
              "teamPixelsTotal": sum(item["teamPixels"] for item in results),
              "shadowOnlyPixelsTotal": sum(item["shadowOnlyPixels"] for item in results),
              "limitations": "Semantic sprites only; native Knight atlas and in-game route are separate"}
    if opt.report:
        target = opt.report.resolve()
        if target.exists():
            raise FileExistsError(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
