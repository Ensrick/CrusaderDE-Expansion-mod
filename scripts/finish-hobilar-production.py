"""Finish and validate one action of a gated semantic Hobilar candidate.

Consumes raw neutral beauty, Raw cross/pennant mask and compact posed geometry.
Every completed frame has a SHA-checked checkpoint and exact crop/pivot data.
This script does not make native Knight slots, atlases or game files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


SHADOW_ALPHA = 149
GREEN_INTERCEPT = 189.84
GREEN_SLOPE_NATIVE_64 = 2.23457
SUPERSAMPLE = 3


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_atomic(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def save_png_atomic(image: Image.Image, path: Path) -> None:
    temp = path.with_name(path.stem + ".part.png")
    image.save(temp, format="PNG")
    os.replace(temp, path)


def complete_finished(meta_path: Path, finished: Path, raw_meta_sha: str, job_sha: str) -> bool:
    if not meta_path.is_file():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("rawMetaSha256") != raw_meta_sha or meta.get("jobSha256") != job_sha:
            return False
        return all((finished / value["file"]).is_file() and
                   sha256(finished / value["file"]) == value["sha256"]
                   for value in meta["outputs"].values())
    except (ValueError, KeyError, OSError):
        return False


def finish_frame(frame: dict, raw_meta: dict, raw: Path, finished: Path,
                 ppu: float, job_sha: str, raw_meta_sha: str) -> dict:
    key = frame["key"]
    if raw_meta["key"] != key or raw_meta["shadowGroups"] != ["rider", "horse", "shield"]:
        raise ValueError(f"{key}: wrong raw checkpoint or non-compact shadow")
    paths = {name: raw / item["file"] for name, item in raw_meta["outputs"].items()}
    for name, path in paths.items():
        if sha256(path) != raw_meta["outputs"][name]["sha256"]:
            raise ValueError(f"{key}: {name} raw SHA-256 differs")
    color = Image.open(paths["color"]).convert("RGBA")
    raw_mask = Image.open(paths["mask"]).convert("RGBA")
    if color.size != raw_mask.size or color.getchannel("A").tobytes() != raw_mask.getchannel("A").tobytes():
        raise AssertionError(f"{key}: raw color and team mask alpha differ")
    w, h = color.size
    mask_source = np.asarray(raw_mask, dtype=np.uint8)
    if np.any(mask_source[:, :, 1:3]):
        raise AssertionError(f"{key}: raw mask G or B is nonzero")
    geometry = json.loads(paths["shadow"].read_text(encoding="utf-8"))
    triangles = geometry["triangles"]
    if geometry["groups"] != ["rider", "horse", "shield"] or len(triangles) != raw_meta["shadowTriangleCount"]:
        raise AssertionError(f"{key}: shadow geometry changed")
    union = Image.new("L", (w * SUPERSAMPLE, h * SUPERSAMPLE))
    draw = ImageDraw.Draw(union)
    for triangle in triangles:
        if len(triangle) != 3:
            raise AssertionError(f"{key}: malformed projected triangle")
        draw.polygon([(round(x * SUPERSAMPLE), round(y * SUPERSAMPLE)) for x, y in triangle], fill=255)
    shadow = union.resize((w, h), Image.Resampling.LANCZOS)
    shadow = shadow.point(lambda value: round(value * SHADOW_ALPHA / 255))
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_layer.putalpha(shadow)
    result = Image.alpha_composite(shadow_layer, color)
    source_alpha = np.asarray(color.getchannel("A"), dtype=np.float32)
    final_alpha = np.asarray(result.getchannel("A"), dtype=np.uint8)
    mask_array = np.zeros((h, w, 4), dtype=np.uint8)
    mask_array[:, :, 0] = np.rint(mask_source[:, :, 0].astype(np.float32) * source_alpha /
                                 np.maximum(final_alpha.astype(np.float32), 1)).astype(np.uint8)
    pivot = raw_meta["pivotBottomOrigin"]
    if any(abs(pivot[i] - frame["groundPivotBottomOriginNormalized"][i]) > 1e-5 for i in (0, 1)):
        raise AssertionError(f"{key}: plan/raw pivot mismatch")
    ground_y = (1 - pivot[1]) * h
    rows = np.arange(h, dtype=np.float32)[:, None]
    mask_array[:, :, 1] = np.clip(np.rint(GREEN_INTERCEPT +
                                         GREEN_SLOPE_NATIVE_64 * 64 / ppu * (rows - ground_y)),
                                  0, 255).astype(np.uint8)
    mask_array[:, :, 3] = final_alpha
    mask_array[final_alpha == 0, :] = 0
    final_mask = Image.fromarray(mask_array, "RGBA")
    bounds = result.getchannel("A").getbbox()
    if bounds is None or not (bounds[0] > 0 and bounds[1] > 0 and bounds[2] < w and bounds[3] < h):
        raise AssertionError(f"{key}: empty or canvas-clipped finished frame: {bounds}")
    x0, y0, x1, y1 = bounds
    crop_w, crop_h = x1 - x0, y1 - y0
    cropped_pivot = [(pivot[0] * w - x0) / crop_w,
                     1 - (ground_y - y0) / crop_h]
    if not (0 <= cropped_pivot[0] <= 1 and 0 <= cropped_pivot[1] <= 1):
        raise AssertionError(f"{key}: pivot outside crop: {cropped_pivot}")
    source_array = np.asarray(color, dtype=np.uint8)
    result_array = np.asarray(result, dtype=np.uint8)
    shadow_only = (source_array[:, :, 3] == 0) & (result_array[:, :, 3] > 0)
    if not np.any(shadow_only) or np.any(mask_array[:, :, 0][shadow_only]):
        raise AssertionError(f"{key}: missing shadow-only pixels or team tint on shadow")
    if not np.any(mask_array[:, :, 0]):
        raise AssertionError(f"{key}: no visible team color")
    if not np.array_equal(result_array[:, :, 3], mask_array[:, :, 3]) or np.any(mask_array[:, :, 2]):
        raise AssertionError(f"{key}: alpha or blue-channel mismatch")
    color_path = finished / "color" / f"{key}.png"
    mask_path = finished / "mask" / f"{key}_m.png"
    save_png_atomic(result.crop(bounds), color_path)
    save_png_atomic(final_mask.crop(bounds), mask_path)
    # Reopen the actual files before the checkpoint becomes visible to resume.
    final_color = np.asarray(Image.open(color_path).convert("RGBA"), dtype=np.uint8)
    final_team = np.asarray(Image.open(mask_path).convert("RGBA"), dtype=np.uint8)
    if not np.array_equal(final_color[:, :, 3], final_team[:, :, 3]):
        raise AssertionError(f"{key}: saved color/mask alpha differ")
    if np.any(final_team[:, :, 2]):
        raise AssertionError(f"{key}: saved mask B nonzero")
    expected_green = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_NATIVE_64 * 64 / ppu *
                                    (np.arange(y0, y1)[:, None] - ground_y)), 0, 255).astype(np.uint8)
    visible = final_team[:, :, 3] > 0
    if not np.array_equal(final_team[:, :, 1][visible],
                          np.broadcast_to(expected_green, final_team[:, :, 1].shape)[visible]):
        raise AssertionError(f"{key}: saved cutaway G gradient differs")
    return {
        "schema": "hobilar-finished-frame-v1", "key": key, "jobSha256": job_sha,
        "rawMetaSha256": raw_meta_sha, "action": frame["action"],
        "direction": frame["direction"], "sampleIndex": frame["sampleIndex"],
        "timeSeconds": frame["timeSeconds"], "sourceFrames": frame["sourceFrames"],
        "sourceCanvas": [w, h], "cropBoundsTopOrigin": list(bounds),
        "cropSize": [crop_w, crop_h], "originalPivotBottomOrigin": pivot,
        "croppedPivotBottomOrigin": cropped_pivot,
        "shadowOnlyPixels": int(shadow_only.sum()),
        "shadowAlphaMax": shadow.getextrema()[1],
        "shadowGroups": ["rider", "horse", "shield"],
        "teamPixels": int(np.count_nonzero(mask_array[:, :, 0])),
        "validated": {"alphaIdentical": True, "blueZero": True,
                      "cutawayGreenCorrect": True, "shadowUntinted": True,
                      "pivotPreserved": True, "noCanvasClipping": True},
        "outputs": {
            "color": {"file": str(color_path.relative_to(finished)), "sha256": sha256(color_path)},
            "mask": {"file": str(mask_path.relative_to(finished)), "sha256": sha256(mask_path)},
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--action", required=True)
    parser.add_argument("--keys", required=True, help="Comma-separated bounded smoke keys")
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-production-job-v1" or not job.get("reviewGateSha256"):
        raise ValueError("Missing reviewed Hobilar production job")
    if job.get("status") != "first-pass semantic donor frames only; no native atlas, pack or install":
        raise ValueError("The production finisher cannot run on a synthetic or atlas job")
    if job["codeHashes"]["scripts/finish-hobilar-production.py"] != sha256(Path(__file__)):
        raise ValueError("Finisher changed after job approval")
    if job["reviewGateSha256"] != sha256(Path(job["reviewGateFile"])):
        raise ValueError("Review gate changed after job creation")
    job_sha = sha256(job_path)
    plan_path = Path(job["plan"])
    if job["sourceHashes"]["plan"]["sha256"] != sha256(plan_path):
        raise ValueError("Batch plan changed after job creation")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    actions = {action["name"]: action for action in plan["actions"]}
    if opt.action not in actions:
        raise ValueError(f"Unknown action {opt.action}")
    requested = {key.strip() for key in opt.keys.split(",") if key.strip()}
    if requested != {"lc_idle_1_d00_f010", "lc_idle_1_d02_f010"} or opt.action != "lc_idle_1":
        raise ValueError("Only the two-facing idle smoke is enabled; native target mapping is pending")
    raw, finished = candidate / "raw", candidate / "finished"
    for sub in ("color", "mask", "meta", "actions"):
        (finished / sub).mkdir(parents=True, exist_ok=True)
    frames = [frame for frame in plan["frames"] if frame["key"] in requested]
    if len(frames) != 2:
        raise ValueError("The two smoke keys are absent from the batch plan")
    completed = skipped = 0
    for frame in frames:
        key = frame["key"]
        raw_meta_path = raw / "meta" / f"{key}.json"
        if not raw_meta_path.is_file():
            raise FileNotFoundError(f"Raw frame missing: {raw_meta_path}")
        raw_meta_sha = sha256(raw_meta_path)
        meta_path = finished / "meta" / f"{key}.json"
        if complete_finished(meta_path, finished, raw_meta_sha, job_sha):
            skipped += 1
            continue
        raw_meta = json.loads(raw_meta_path.read_text(encoding="utf-8"))
        if raw_meta["jobSha256"] != job_sha:
            raise ValueError(f"{key}: raw frame belongs to another job")
        record = finish_frame(frame, raw_meta, raw, finished,
                              job["settings"]["pixelsPerUnit"], job_sha, raw_meta_sha)
        write_json_atomic(meta_path, record)
        completed += 1
    print(json.dumps({"action": opt.action, "finished": completed, "skipped": skipped,
                      "expected": len(frames), "semanticManifestReady": False,
                      "scope": "two-facing idle smoke only"},
                     indent=2))


if __name__ == "__main__":
    main()
