"""Contact sheet of every exact target phase for one finished Hobilar action/facing.

Read-only QA helper; it verifies finished sprite hashes and aligns ground pivots.
The sheet is displayed at native PPU64 for action continuity review.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--action", required=True)
    parser.add_argument("--direction", type=int, required=True)
    parser.add_argument("--columns", type=int, default=6)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    candidate, output = opt.candidate.resolve(), opt.out.resolve()
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError(output)
    if not 0 <= opt.direction < 8 or opt.columns < 1:
        raise ValueError("Invalid direction or column count")
    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    plan_path = Path(job["plan"])
    if sha256(plan_path) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Frozen target plan SHA changed")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    selected = {}
    for record in plan["records"]:
        if record["donorClip"] != opt.action or record["donorDirection"] != opt.direction:
            continue
        phase = record["targetPhaseFraction"]
        fraction = Fraction(phase["numerator"], phase["denominator"])
        prior = selected.setdefault(fraction, record)
        if prior["renderKey"] != record["renderKey"]:
            raise ValueError(f"Ambiguous phase {fraction}")
    if not selected:
        raise ValueError("No target poses for requested action/facing")
    ordered = sorted(selected.items())
    rows = (len(ordered) + opt.columns - 1) // opt.columns
    cell_w, cell_h = 300, 280
    sheet = Image.new("RGB", (cell_w * opt.columns, cell_h * rows), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    report = []
    for index, (phase, record) in enumerate(ordered):
        key = record["renderKey"]
        meta_path = candidate / "finished/meta" / f"{key}.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["schema"] != "hobilar-knight-target-finished-v1" or meta["renderKey"] != key:
            raise ValueError(f"Wrong finished metadata: {key}")
        color_entry = meta["outputs"]["color"]
        color_path = candidate / "finished" / color_entry["file"]
        if sha256(color_path) != color_entry["sha256"]:
            raise ValueError(f"Changed finished sprite: {key}")
        sprite = Image.open(color_path).convert("RGBA")
        pivot = meta["croppedPivotBottomOrigin"]
        scale = 64 / job["settings"]["pixelsPerUnit"]
        local_pivot = (sprite.width * pivot[0] * scale, sprite.height * (1 - pivot[1]) * scale)
        sprite = sprite.resize((round(sprite.width * scale), round(sprite.height * scale)),
                               Image.Resampling.LANCZOS)
        x0, y0 = (index % opt.columns) * cell_w, (index // opt.columns) * cell_h
        anchor_x, anchor_y = x0 + cell_w // 2, y0 + 239
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), outline=(80, 80, 80))
        draw.line((x0, anchor_y, x0 + cell_w, anchor_y), fill=(166, 166, 166))
        sheet.paste(sprite, (round(anchor_x - local_pivot[0]),
                             round(anchor_y - local_pivot[1])), sprite)
        draw.ellipse((anchor_x - 2, anchor_y - 2, anchor_x + 2, anchor_y + 2), fill=(240, 75, 75))
        draw.text((x0 + 6, y0 + 5), f"{opt.action} d{opt.direction:02d} phase {phase}",
                  font=font, fill="white")
        draw.text((x0 + 6, y0 + 20), key, font=font, fill="white")
        report.append({"phase": str(phase), "renderKey": key,
                       "finishedMetaSha256": sha256(meta_path),
                       "colorSha256": color_entry["sha256"]})
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    output.with_suffix(".json").write_text(json.dumps({
        "schema": "hobilar-knight-finished-all-phases-review-v1",
        "jobSha256": sha256(job_path), "planSha256": sha256(plan_path),
        "action": opt.action, "direction": opt.direction, "pixelScale": 64,
        "sheet": str(output), "sheetSha256": sha256(output), "rows": report,
    }, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
