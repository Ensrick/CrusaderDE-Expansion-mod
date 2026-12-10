"""Review already-rendered raw death poses while a full job is paused.

Read-only source inspection. This does not invoke Blender, the game, a
finisher, or the atlas packer. It shows the first 11 of 24 exact phases at
two front-quarter/flank facings and labels the sheet as unfinished raw art.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
PHASES = (0, 1, 2, 4, 6, 8, 9, 10)
DIRECTIONS = (5, 6)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    out = opt.out.resolve()
    manifest_path = out.with_suffix(".json")
    if out.exists() or manifest_path.exists():
        raise FileExistsError(out if out.exists() else manifest_path)
    job = json.loads((candidate / "job.json").read_text(encoding="utf-8"))
    plan_path = Path(job["plan"])
    if sha256(plan_path) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Frozen target plan changed")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    selected = {}
    for record in plan["records"]:
        if record["donorClip"] != "lc_death" or record["donorDirection"] not in DIRECTIONS:
            continue
        phase = record["targetPhaseFraction"]
        fraction = Fraction(phase["numerator"], phase["denominator"])
        if fraction in {Fraction(value, 23) for value in PHASES}:
            selected[(record["donorDirection"], fraction)] = record["renderKey"]
    if len(selected) != len(DIRECTIONS) * len(PHASES):
        raise ValueError("Expected 16 distinct exact death render keys")
    cell_w, cell_h = 300, 270
    sheet = Image.new("RGB", (cell_w * 4, cell_h * 4), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    rows = []
    for direction_index, direction in enumerate(DIRECTIONS):
        for phase_index, phase in enumerate(PHASES):
            key = selected[direction, Fraction(phase, 23)]
            meta_path = candidate / "raw/meta" / f"{key}.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta["schema"] != "hobilar-knight-target-raw-v1" or meta["renderKey"] != key:
                raise ValueError(f"Wrong raw target metadata: {key}")
            entry = meta["outputs"]["color"]
            image_path = candidate / "raw" / entry["file"]
            if sha256(image_path) != entry["sha256"]:
                raise ValueError(f"Raw color changed: {key}")
            image = Image.open(image_path).convert("RGBA")
            full_w, full_h = image.size
            bounds = image.getchannel("A").getbbox()
            if bounds is None:
                raise ValueError(f"Blank raw image: {key}")
            image = image.crop(bounds)
            pivot = meta["pivotBottomOrigin"]
            scale = 64 / job["settings"]["pixelsPerUnit"]
            local = ((pivot[0] * full_w - bounds[0]) * scale,
                     ((1 - pivot[1]) * full_h - bounds[1]) * scale)
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
            position = direction_index * 8 + phase_index
            x0, y0 = (position % 4) * cell_w, (position // 4) * cell_h
            ax, ay = x0 + cell_w // 2, y0 + 226
            draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), outline=(80, 80, 80))
            draw.line((x0, ay, x0 + cell_w, ay), fill=(166, 166, 166))
            sheet.paste(image, (round(ax - local[0]), round(ay - local[1])), image)
            draw.ellipse((ax - 2, ay - 2, ax + 2, ay + 2), fill=(240, 75, 75))
            draw.text((x0 + 6, y0 + 5), f"RAW death d{direction:02d} phase {phase}/23", font=font, fill="white")
            draw.text((x0 + 6, y0 + 20), key, font=font, fill="white")
            rows.append({"renderKey": key, "donorDirection": direction,
                         "phase": {"numerator": phase, "denominator": 23},
                         "rawColorSha256": entry["sha256"], "rawMetaSha256": sha256(meta_path),
                         "pennantRootError": meta["pennant"]["rootError"],
                         "shieldRigLocalX": meta["shieldRigLocalX"]})
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    manifest_path.write_text(json.dumps({
        "schema": "hobilar-knight-raw-death-review-v1",
        "status": "partial raw beauty only; final 24-phase death and native mask/shadow pending",
        "candidate": str(candidate), "sheet": str(out), "sheetSha256": sha256(out),
        "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
