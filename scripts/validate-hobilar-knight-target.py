"""Independently validate exact-rational Hobilar Knight target PNGs and aliases.

--allow-partial audits the two-slot smoke; the default requires all 944 unique
renders and all 2,080 hashed native aliases. No atlas or game is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
GREEN_INTERCEPT = 189.84
GREEN_SLOPE_NATIVE_64 = 2.23457


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def checked(candidate: Path, relative: str, expected_sha: str) -> Path:
    path = (candidate / relative).resolve()
    if not path.is_relative_to(candidate) or not path.is_file() or sha256(path) != expected_sha:
        raise AssertionError(f"Missing, escaped or modified target output: {relative}")
    return path


def validate_render(candidate: Path, key: str, group: list[dict], job_sha: str, ppu: float) -> dict:
    record = group[0]
    raw_meta_path = candidate / "raw/meta" / f"{key}.json"
    final_meta_path = candidate / "finished/meta" / f"{key}.json"
    raw, final = load(raw_meta_path), load(final_meta_path)
    if raw.get("schema") != "hobilar-knight-target-raw-v1" or \
       final.get("schema") != "hobilar-knight-target-finished-v1" or \
       raw.get("jobSha256") != job_sha or final.get("jobSha256") != job_sha or \
       raw.get("renderKey") != key or final.get("renderKey") != key or \
       final.get("rawMetaSha256") != sha256(raw_meta_path):
        raise AssertionError(f"{key}: raw/finished target identity mismatch")
    names = [item["sprite"] for item in group]
    if raw.get("nativeAliases") != names or final.get("nativeAliases") != names:
        raise AssertionError(f"{key}: native alias group changed")
    phase = record["targetPhaseFraction"]
    fraction = Fraction(phase["numerator"], phase["denominator"])
    if raw.get("targetPhaseFraction") != phase or final.get("targetPhaseFraction") != phase or \
       raw.get("sourceFrames") != record["sourceFrames"] or \
       final.get("sourceFrames") != record["sourceFrames"] or \
       abs(raw.get("timelineFrame", 0) - float(1 + 100 * fraction)) > 1e-6 or \
       abs(raw.get("donorTimeSeconds", -1) - float(fraction) * record["targetDurationSeconds"]) > 1e-6:
        raise AssertionError(f"{key}: source frames or exact rational phase changed")
    if raw.get("shieldMaterialPolicy") != "face-neutral-uvmask-v1" or \
       final.get("shieldMaterialPolicy") != "face-neutral-uvmask-v1":
        raise AssertionError(f"{key}: unknown shield material policy")
    if raw.get("shieldRigLocalX", 0) <= 0 or raw.get("pennant", {}).get("rootError", 1) > 0.05:
        raise AssertionError(f"{key}: shield or pennant detached")
    if raw.get("shadowGroups") != ["rider", "horse", "shield"] or \
       final.get("shadowGroups") != ["rider", "horse", "shield"] or \
       final.get("shadowAlphaMax", 256) > 149:
        raise AssertionError(f"{key}: compact cavalry shadow rules changed")
    raw_files = {kind: checked(candidate, str(Path("raw") / item["file"]), item["sha256"])
                 for kind, item in raw["outputs"].items()}
    final_files = {kind: checked(candidate, str(Path("finished") / item["file"]), item["sha256"])
                   for kind, item in final["outputs"].items()}
    if set(raw_files) != {"color", "mask", "shadow"} or set(final_files) != {"color", "mask"}:
        raise AssertionError(f"{key}: missing color, mask or shadow output")
    geometry = load(raw_files["shadow"])
    if geometry.get("groups") != ["rider", "horse", "shield"] or \
       len(geometry.get("triangles", [])) != raw["shadowTriangleCount"]:
        raise AssertionError(f"{key}: projected geometry changed")
    raw_color = np.asarray(Image.open(raw_files["color"]).convert("RGBA"), dtype=np.uint8)
    raw_mask = np.asarray(Image.open(raw_files["mask"]).convert("RGBA"), dtype=np.uint8)
    color = np.asarray(Image.open(final_files["color"]).convert("RGBA"), dtype=np.uint8)
    mask = np.asarray(Image.open(final_files["mask"]).convert("RGBA"), dtype=np.uint8)
    if raw_color.shape != raw_mask.shape or not np.array_equal(raw_color[:, :, 3], raw_mask[:, :, 3]) or \
       np.any(raw_mask[:, :, 1:3]):
        raise AssertionError(f"{key}: raw beauty/team alpha or G/B incorrect")
    if color.shape != mask.shape or not np.array_equal(color[:, :, 3], mask[:, :, 3]) or \
       np.any(mask[:, :, 2]) or not np.any(mask[:, :, 0]):
        raise AssertionError(f"{key}: finished beauty/team alpha, B or selection incorrect")
    h, w = raw_color.shape[:2]
    x0, y0, x1, y1 = final["cropBoundsTopOrigin"]
    if not (0 < x0 < x1 < w and 0 < y0 < y1 < h) or \
       final["sourceCanvas"] != [w, h] or final["cropSize"] != [x1 - x0, y1 - y0] or \
       color.shape[:2] != (y1 - y0, x1 - x0):
        raise AssertionError(f"{key}: invalid or clipped source crop")
    source_crop = raw_color[y0:y1, x0:x1]
    raw_mask_crop = raw_mask[y0:y1, x0:x1]
    opaque = source_crop[:, :, 3] == 255
    if np.any(opaque) and not np.array_equal(color[:, :, :3][opaque], source_crop[:, :, :3][opaque]):
        raise AssertionError(f"{key}: opaque donor color was altered")
    shadow_only = (source_crop[:, :, 3] == 0) & (color[:, :, 3] > 0)
    if not np.any(shadow_only) or np.any(color[:, :, :3][shadow_only]) or \
       np.any(mask[:, :, 0][shadow_only]) or \
       np.any(mask[:, :, 0] > raw_mask_crop[:, :, 0]):
        raise AssertionError(f"{key}: shadow or team selection incorrect")
    if int(shadow_only.sum()) != final["shadowOnlyPixels"] or \
       int(np.count_nonzero(mask[:, :, 0])) != final["teamPixels"]:
        raise AssertionError(f"{key}: recorded shadow/team pixel counts differ")
    pivot = record["groundPivotBottomOriginNormalized"]
    if any(abs(raw["pivotBottomOrigin"][i] - pivot[i]) > 1e-5 or
           abs(final["originalPivotBottomOrigin"][i] - pivot[i]) > 1e-5 for i in (0, 1)):
        raise AssertionError(f"{key}: ground pivot differs from target plan")
    ground_y = (1 - pivot[1]) * h
    cropped_pivot = [(pivot[0] * w - x0) / (x1 - x0), 1 - (ground_y - y0) / (y1 - y0)]
    if any(abs(cropped_pivot[i] - final["croppedPivotBottomOrigin"][i]) > 1e-6 or
           not 0 <= cropped_pivot[i] <= 1 for i in (0, 1)):
        raise AssertionError(f"{key}: crop shifted or lost pivot")
    expected_green = np.clip(np.rint(GREEN_INTERCEPT + GREEN_SLOPE_NATIVE_64 * 64 / ppu *
                                    (np.arange(y0, y1)[:, None] - ground_y)), 0, 255).astype(np.uint8)
    visible = mask[:, :, 3] > 0
    if not np.array_equal(mask[:, :, 1][visible],
                          np.broadcast_to(expected_green, mask[:, :, 1].shape)[visible]):
        raise AssertionError(f"{key}: native G cutaway differs")
    return {"renderKey": key, "nativeAliases": len(group),
            "teamPixels": final["teamPixels"], "shadowOnlyPixels": final["shadowOnlyPixels"],
            "cropSize": final["cropSize"], "pivotPreserved": True}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--report", type=Path)
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    job_path = candidate / "job.json"
    job = load(job_path)
    if job.get("schema") != "hobilar-knight-target-job-v1":
        raise AssertionError("Missing exact target render job")
    job_sha = sha256(job_path)
    for name, entry in job["sourceHashes"].items():
        if sha256(Path(entry["path"])) != entry["sha256"]:
            raise AssertionError(f"Frozen donor/art source changed: {name}")
    for name, digest in job["codeHashes"].items():
        if sha256(ROOT / name) != digest:
            raise AssertionError(f"Frozen pipeline code changed: {name}")
    plan = load(Path(job["plan"]))
    if plan.get("schema") != "hobilar-knight-target-plan-v1" or len(plan["records"]) != 2080 or \
       plan.get("uniqueDirectRenderCount") != 944:
        raise AssertionError("Wrong target plan coverage")
    grouped: dict[str, list[dict]] = {}
    for record in plan["records"]:
        grouped.setdefault(record["renderKey"], []).append(record)
    if len(grouped) != 944:
        raise AssertionError("Target plan direct-render grouping changed")
    meta_dir = candidate / "finished/meta"
    present = {path.stem for path in meta_dir.glob("*.json")}
    if not present or present - set(grouped):
        raise AssertionError("No target renders or unexpected finished render keys")
    if job["mode"] == "smoke" and present != set(job["smokeRenderKeys"]):
        raise AssertionError("Smoke candidate includes wrong target phases")
    if not opt.allow_partial and len(present) != 944:
        raise AssertionError(f"Native target candidate has only {len(present)} of 944 unique renders")
    checked_rows = [validate_render(candidate, key, grouped[key], job_sha,
                                    job["settings"]["pixelsPerUnit"])
                    for key in sorted(present)]
    alias_path = candidate / ("aliases.partial.json" if opt.allow_partial else "native-aliases.json")
    aliases = load(alias_path)
    expected_aliases = plan["records"]
    if aliases.get("schema") != "hobilar-knight-native-aliases-v1" or \
       aliases.get("jobSha256") != job_sha or aliases.get("targetPlanSha256") != sha256(Path(job["plan"])) or \
       aliases.get("nativeSlotCount") != 2080 or aliases.get("uniqueRenderCount") != 944 or \
       aliases.get("uniqueRendersPresent") != len(present) or \
       len(aliases.get("aliases", [])) != 2080:
        raise AssertionError("Alias manifest header or slot count differs")
    rendered_slots = 0
    for row, source in zip(aliases["aliases"], expected_aliases):
        for field in ("sprite", "nativeIndex", "suffix", "nativeBlock", "nativeFacing",
                      "donorDirection", "donorClip", "renderKey", "targetPhaseFraction", "sourceFrames"):
            if row.get(field) != source[field]:
                raise AssertionError(f"Native alias differs from target plan: {source['sprite']} {field}")
        if source["renderKey"] in present:
            rendered_slots += 1
            if row.get("status") != "rendered" or not all(k in row for k in ("color", "mask", "finishedMeta")):
                raise AssertionError(f"Rendered alias has no hashed output: {source['sprite']}")
            for kind in ("color", "mask", "finishedMeta"):
                checked(candidate, row[kind]["file"], row[kind]["sha256"])
        elif row.get("status") != "planned" or any(k in row for k in ("color", "mask", "finishedMeta")):
            raise AssertionError(f"Unrendered alias claims an output: {source['sprite']}")
    if aliases.get("renderedNativeSlots") != rendered_slots or \
       aliases.get("packable") is not (len(present) == 944 and job["mode"] == "full"):
        raise AssertionError("Native alias completion or packability flag differs")
    result = {"status": "pass", "mode": job["mode"], "complete": len(present) == 944,
              "uniqueRendersChecked": len(present), "uniqueRendersPlanned": 944,
              "nativeAliasesChecked": rendered_slots, "nativeSlotsPlanned": 2080,
              "teamPixelsTotal": sum(row["teamPixels"] for row in checked_rows),
              "shadowOnlyPixelsTotal": sum(row["shadowOnlyPixels"] for row in checked_rows),
              "limitations": "No atlas, game install or user in-game QA"}
    if opt.report:
        path = opt.report.resolve()
        if path.exists():
            raise FileExistsError(path)
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
