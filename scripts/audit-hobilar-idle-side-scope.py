"""Normally read-only 96-source audit of a Hobilar idle pennant side change.

Each finished cropped sprite is restored to its original 512px source canvas.
Only pixels inside the union of the old/new projected pennant bounds (plus a
small antialiasing margin) may change. This proves the visible rider, horse,
spear and team mask *outside that region* are identical; source images have no
separate object layers, so pixels hidden behind the pennant cannot be audited.
The raw shadow geometry and the ground pivot must match for every source.
No atlas or installed game file is read or written. Only an explicit
``--diff-image`` argument writes one offline diagnostic PNG.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CANVAS = (512, 512)
SOURCE_COUNT = 96


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_file(root: Path, entry: dict, label: str) -> Path:
    require(isinstance(entry, dict) and set(entry) == {"file", "sha256"},
            f"{label}: expected file and SHA-256")
    path = (root / entry["file"].replace("\\", "/")).resolve()
    require(path.is_relative_to(root) and path.is_file(),
            f"{label}: missing file or path outside overlay")
    require(sha256(path) == entry["sha256"], f"{label}: SHA-256 mismatch")
    return path


def load_overlay(folder: Path) -> dict:
    root = folder.resolve()
    manifest = read_json(root / "idle-overlay.json")
    raw_path = root / "manifest.json"
    raw = read_json(raw_path)
    require(manifest.get("schema") == "hobilar-knight-idle-overlay-v1" and
            raw.get("schema") == "hobilar-idle-spear-proof-v1" and
            manifest.get("rawManifestSha256") == sha256(raw_path) and
            manifest.get("pixelsPerUnit") == raw.get("pixelsPerUnit") == 82.0 and
            raw.get("angleDegrees") == 62.0 and raw.get("samples") == 64 and
            raw.get("allIdle") is True and raw.get("edgeAttached") is True,
            f"{root}: incomplete or incompatible PPU82 idle overlay")
    entries = manifest.get("sources")
    rows = raw.get("rows")
    require(isinstance(entries, list) and len(entries) == SOURCE_COUNT and
            isinstance(rows, list) and len(rows) == SOURCE_COUNT,
            f"{root}: expected exactly {SOURCE_COUNT} finished/raw sources")
    keyed = {entry["sourceKey"]: entry for entry in entries}
    raw_keyed = {row["renderKey"]: row for row in rows}
    require(len(keyed) == len(raw_keyed) == SOURCE_COUNT and
            set(keyed) == set(raw_keyed) and
            all(key.startswith("lc_idle_1_d") for key in keyed),
            f"{root}: missing or duplicated idle source key")
    return {"root": root, "manifest": manifest, "raw": raw,
            "entries": keyed, "rows": raw_keyed}


def full_canvas(overlay: dict, key: str, kind: str) -> tuple[np.ndarray, dict]:
    root = overlay["root"]
    entry = overlay["entries"][key]
    meta_path = checked_file(root, entry["meta"], f"{key} meta")
    meta = read_json(meta_path)
    file = checked_file(root, entry[kind], f"{key} {kind}")
    bounds = meta.get("cropBoundsTopOrigin")
    size = meta.get("cropSize")
    require(meta.get("schema") == "hobilar-knight-idle-overlay-source-v1" and
            meta.get("sourceKey") == key and meta.get("sourceCanvas") == list(CANVAS) and
            meta.get("pixelsPerUnit") == 82.0 and
            meta.get("outputs", {}).get(kind, {}).get("sha256") == entry[kind]["sha256"] and
            isinstance(bounds, list) and len(bounds) == 4 and
            all(isinstance(v, int) for v in bounds) and
            0 <= bounds[0] < bounds[2] <= CANVAS[0] and
            0 <= bounds[1] < bounds[3] <= CANVAS[1] and
            size == [bounds[2] - bounds[0], bounds[3] - bounds[1]],
            f"{key}: invalid finished {kind} metadata")
    with Image.open(file) as png:
        image = np.asarray(png.convert("RGBA"), dtype=np.uint8)
    require(image.shape == (size[1], size[0], 4), f"{key}: {kind} crop size differs")
    canvas = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    canvas[bounds[1]:bounds[3], bounds[0]:bounds[2]] = image
    return canvas, meta


def validate_pivot(meta: dict, key: str) -> tuple[float, float]:
    original = meta.get("originalPivotBottomOrigin")
    cropped = meta.get("croppedPivotBottomOrigin")
    require(isinstance(original, list) and isinstance(cropped, list) and
            len(original) == len(cropped) == 2 and
            all(isinstance(v, (int, float)) and math.isfinite(v) for v in original + cropped),
            f"{key}: missing or nonfinite pivot")
    left, top, right, bottom = meta["cropBoundsTopOrigin"]
    calculated = ((original[0] * CANVAS[0] - left) / (right - left),
                  (original[1] * CANVAS[1] - (CANVAS[1] - bottom)) / (bottom - top))
    require(all(abs(calculated[i] - cropped[i]) < 1e-6 for i in range(2)),
            f"{key}: cropped pivot does not preserve original canvas pivot")
    return tuple(float(v) for v in original)


def shadow_sha(overlay: dict, key: str) -> str:
    raw_meta = read_json(overlay["root"] / "raw/meta" / f"{key}.json")
    require(raw_meta.get("schema") == "hobilar-idle-spear-raw-v1" and
            raw_meta.get("sourceKey") == key and
            raw_meta.get("shadowGroups") == ["rider", "horse", "shield"] and
            raw_meta.get("shadowTriangleCount") == 1807,
            f"{key}: raw shadow metadata differs")
    shadow = raw_meta.get("outputs", {}).get("shadow")
    checked_file(overlay["root"] / "raw", shadow, f"{key} shadow")
    return shadow["sha256"]


def flag_region(old: dict, new: dict, key: str, pad: int) -> np.ndarray:
    region = np.zeros((CANVAS[1], CANVAS[0]), dtype=bool)
    for overlay in (old, new):
        row = overlay["rows"][key]
        bounds = row.get("flagProjectedBoundsPixels")
        require(isinstance(bounds, list) and len(bounds) == 4 and
                all(isinstance(v, (int, float)) and math.isfinite(v) for v in bounds) and
                0 <= bounds[0] < bounds[2] <= CANVAS[0] and
                0 <= bounds[1] < bounds[3] <= CANVAS[1],
                f"{key}: invalid projected pennant bounds")
        left = max(0, math.floor(bounds[0]) - pad)
        top = max(0, math.floor(bounds[1]) - pad)
        right = min(CANVAS[0], math.ceil(bounds[2]) + pad)
        bottom = min(CANVAS[1], math.ceil(bounds[3]) + pad)
        region[top:bottom, left:right] = True
    require(int(region.sum()) < CANVAS[0] * CANVAS[1] * 0.08,
            f"{key}: pennant comparison region covers over 8% of canvas")
    return region


def compare(old: dict, new: dict, pad: int) -> dict:
    old_top, new_top = old["manifest"], new["manifest"]
    for field in ("baseJobSha256", "pixelsPerUnit", "baseAtlasSha256",
                  "baseMaskSha256", "baseJsonSha256"):
        require(old_top.get(field) == new_top.get(field),
                f"Overlay frozen source differs: {field}")
    require(set(old["entries"]) == set(new["entries"]),
            "Overlay source key sets differ")
    totals = {"colorChangedInsideFlag": 0, "colorChangedOutsideFlag": 0,
              "maskChangedInsideFlag": 0, "maskChangedOutsideFlag": 0,
              "flagRegionPixels": 0, "colorOutsideAlphaChanged": 0,
              "colorOutsideRGBChanged": 0, "colorOutsideOpaqueChanged": 0}
    failures = []
    rows = []
    outside_rgb_deltas: list[np.ndarray] = []
    outside_premultiplied_deltas: list[np.ndarray] = []
    for key in sorted(old["entries"]):
        old_row, new_row = old["rows"][key], new["rows"][key]
        for field in ("nativeSprite", "direction", "phase", "pivot", "shadowTrianglesUnchanged"):
            require(old_row.get(field) == new_row.get(field),
                    f"{key}: source mapping changed: {field}")
        region = flag_region(old, new, key, pad)
        old_color, old_meta = full_canvas(old, key, "color")
        new_color, new_meta = full_canvas(new, key, "color")
        old_mask, old_mask_meta = full_canvas(old, key, "mask")
        new_mask, new_mask_meta = full_canvas(new, key, "mask")
        require(old_meta == old_mask_meta and new_meta == new_mask_meta,
                f"{key}: color and mask use different crop metadata")
        require(old_meta.get("nativeAliases") == new_meta.get("nativeAliases") and
                old_meta.get("sourceFrames") == new_meta.get("sourceFrames") and
                old_meta.get("sampleIndex") == new_meta.get("sampleIndex") and
                old_meta.get("direction") == new_meta.get("direction"),
                f"{key}: native alias or donor frame mapping changed")
        require(validate_pivot(old_meta, key) == validate_pivot(new_meta, key),
                f"{key}: original ground pivot changed")
        require(shadow_sha(old, key) == shadow_sha(new, key),
                f"{key}: projected rider/horse/shield shadow changed")
        row = {"sourceKey": key, "flagRegionPixels": int(region.sum())}
        for kind, before, after in (("color", old_color, new_color),
                                    ("mask", old_mask, new_mask)):
            deltas = np.abs(before.astype(np.int16) - after.astype(np.int16))
            changed = np.any(deltas != 0, axis=2)
            inside = int(np.count_nonzero(changed & region))
            outside = int(np.count_nonzero(changed & ~region))
            row[f"{kind}ChangedInsideFlag"] = inside
            row[f"{kind}ChangedOutsideFlag"] = outside
            totals[f"{kind}ChangedInsideFlag"] += inside
            totals[f"{kind}ChangedOutsideFlag"] += outside
            if kind == "color":
                outside_pixels = changed & ~region
                alpha_change = deltas[:, :, 3] != 0
                rgb_change = np.any(deltas[:, :, :3] != 0, axis=2)
                row["colorOutsideAlphaChanged"] = int(np.count_nonzero(alpha_change & ~region))
                row["colorOutsideRGBChanged"] = int(np.count_nonzero(rgb_change & ~region))
                row["colorOutsideOpaqueChanged"] = int(np.count_nonzero(
                    outside_pixels & (before[:, :, 3] == 255)))
                for metric in ("colorOutsideAlphaChanged", "colorOutsideRGBChanged",
                               "colorOutsideOpaqueChanged"):
                    totals[metric] += row[metric]
                if outside:
                    ys, xs = np.where(outside_pixels)
                    row["colorOutsideBoundsTopOrigin"] = [
                        int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
                    rgb_max = deltas[:, :, :3].max(axis=2)[outside_pixels]
                    premultiplied = np.rint(
                        rgb_max * before[:, :, 3][outside_pixels] / 255).astype(np.int16)
                    outside_rgb_deltas.append(rgb_max)
                    outside_premultiplied_deltas.append(premultiplied)
                    row["colorOutsideRGBDeltaMedian"] = float(np.median(rgb_max))
                    row["colorOutsideRGBDeltaP95"] = float(np.percentile(rgb_max, 95))
                    row["colorOutsideRGBDeltaMax"] = int(rgb_max.max())
                    row["colorOutsidePremultipliedDeltaMax"] = int(premultiplied.max())
            if outside:
                failures.append(f"{key}: {outside} {kind} pixels changed outside pennant bounds")
        totals["flagRegionPixels"] += row["flagRegionPixels"]
        rows.append(row)
    if not totals["colorChangedInsideFlag"]:
        failures.append("No finished color pixels changed inside the pennant region")
    if outside_rgb_deltas:
        rgb = np.concatenate(outside_rgb_deltas)
        premultiplied = np.concatenate(outside_premultiplied_deltas)
        totals["colorOutsideRGBDeltaMedian"] = float(np.median(rgb))
        totals["colorOutsideRGBDeltaP95"] = float(np.percentile(rgb, 95))
        totals["colorOutsideRGBDeltaP99"] = float(np.percentile(rgb, 99))
        totals["colorOutsideRGBDeltaMax"] = int(rgb.max())
        totals["colorOutsidePremultipliedDeltaP95"] = float(np.percentile(premultiplied, 95))
        totals["colorOutsidePremultipliedDeltaMax"] = int(premultiplied.max())
    return {"status": "PASS" if not failures else "FAIL",
            "baseline": str(old["root"]), "candidate": str(new["root"]),
            "sources": len(rows), "padPixels": pad, "totals": totals,
            "shadowHashesEqual": True, "originalPivotsEqual": True,
            "scope": "Finished 512px idle sources; exact pixels outside old/new pennant bounds",
            "failures": failures[:20], "rows": rows}


def write_diff_image(old: dict, new: dict, key: str, pad: int, output: Path) -> None:
    """Explicitly requested offline image; the normal audit remains read-only."""
    require(key in old["entries"] and key in new["entries"], f"Unknown idle source: {key}")
    require(not output.exists(), f"Refusing to overwrite diff image: {output}")
    before, _ = full_canvas(old, key, "color")
    after, _ = full_canvas(new, key, "color")
    region = flag_region(old, new, key, pad)
    delta = np.abs(before.astype(np.int16) - after.astype(np.int16))
    changed = np.any(delta != 0, axis=2)
    outside = changed & ~region
    inside = changed & region
    backdrop = np.array(Image.new("RGBA", CANVAS, (71, 73, 76, 255)))
    def flatten(pixels: np.ndarray) -> Image.Image:
        layer = Image.fromarray(pixels, "RGBA")
        base = Image.fromarray(backdrop.copy(), "RGBA")
        return Image.alpha_composite(base, layer).convert("RGB")
    old_panel, new_panel = flatten(before), flatten(after)
    marked = np.asarray(new_panel).copy()
    marked[inside] = (255, 185, 30)
    marked[outside] = (255, 40, 45)
    marked_panel = Image.fromarray(marked, "RGB")
    ys, xs = np.where(changed)
    require(len(xs) > 0, "No pixels differ; no diff image to write")
    span = max(int(xs.max() - xs.min()) + 40, int(ys.max() - ys.min()) + 40, 96)
    span = min(span, CANVAS[0])
    center_x, center_y = (int(xs.min() + xs.max()) // 2,
                          int(ys.min() + ys.max()) // 2)
    x0 = min(max(center_x - span // 2, 0), CANVAS[0] - span)
    y0 = min(max(center_y - span // 2, 0), CANVAS[1] - span)
    crop = marked_panel.crop((x0, y0, x0 + span, y0 + span))
    zoom_panel = crop.resize(CANVAS, Image.Resampling.NEAREST)
    sheet = Image.new("RGB", (1040, 1080), (42, 44, 47))
    labels = ("Installed 0.8.13", "Opposite-side candidate",
              "Orange: inside flag bounds | Red: outside", f"Nearest zoom: x{x0}..{x0+span}, y{y0}..{y0+span}")
    panels = (old_panel, new_panel, marked_panel, zoom_panel)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (panel, label) in enumerate(zip(panels, labels)):
        x = 4 + (index % 2) * 520
        y = 4 + (index // 2) * 540
        draw.text((x + 4, y + 4), label, fill="white", font=font)
        sheet.paste(panel, (x + 4, y + 22))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--pad", type=int, default=4,
                        help="Extra pixels around each projected pennant bbox (default: 4)")
    parser.add_argument("--summary-only", action="store_true",
                        help="Omit the 96 per-source rows from stdout JSON")
    parser.add_argument("--diff-key", help="Optional source key for a visual pixel-difference sheet")
    parser.add_argument("--diff-image", type=Path,
                        help="Explicit offline PNG output; requires --diff-key")
    args = parser.parse_args()
    require(0 <= args.pad <= 16, "Pennant padding must be 0..16 px")
    require((args.diff_key is None) == (args.diff_image is None),
            "--diff-key and --diff-image must be given together")
    old, new = load_overlay(args.baseline), load_overlay(args.candidate)
    result = compare(old, new, args.pad)
    if args.diff_key is not None:
        write_diff_image(old, new, args.diff_key, args.pad, args.diff_image.resolve())
        result["diffImage"] = str(args.diff_image.resolve())
    if args.summary_only:
        result.pop("rows")
    print(json.dumps(result, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
