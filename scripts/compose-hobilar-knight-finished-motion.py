"""Read-only eight-phase contact sheet from exact finished Knight target sprites.

Usage: py -3.13 scripts/compose-hobilar-knight-finished-motion.py CANDIDATE
       --action lc_canter --direction 6 --out CANDIDATE/review/canter-d06.png
By default the phases are k/8 (k=0..7). Supply --phases for actions whose
authored rational phase grid differs. All requested phases must exist as
distinct direct-evaluated render keys. Images are displayed at native PPU64
with the ground pivot aligned. This never touches the game or atlas.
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
    parser.add_argument("--phases", default="",
                        help="Eight comma-separated rational phases, e.g. 0/1,2/12,...; default 0/8..7/8")
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    candidate = opt.candidate.resolve()
    if not 0 <= opt.direction < 8:
        raise ValueError("Direction must be 0..7")
    phases = ([Fraction(value.strip()) for value in opt.phases.split(",")]
              if opt.phases else [Fraction(n, 8) for n in range(8)])
    if len(phases) != 8 or len(set(phases)) != 8 or any(not 0 <= phase <= 1 for phase in phases):
        raise ValueError("Supply exactly eight distinct rational phases within 0..1")
    output = opt.out.resolve()
    if output.exists():
        raise FileExistsError(output)
    manifest = output.with_suffix(".json")
    if manifest.exists():
        raise FileExistsError(manifest)
    job = json.loads((candidate / "job.json").read_text(encoding="utf-8"))
    plan_path = Path(job["plan"])
    if sha256(plan_path) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Frozen target plan changed")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    selected: dict[Fraction, dict] = {}
    for record in plan["records"]:
        if record["donorClip"] != opt.action or record["donorDirection"] != opt.direction:
            continue
        phase = record["targetPhaseFraction"]
        fraction = Fraction(phase["numerator"], phase["denominator"])
        if fraction in phases:
            prior = selected.setdefault(fraction, record)
            if prior["renderKey"] != record["renderKey"]:
                raise ValueError(f"Target phase has ambiguous render key: {fraction}")
    if len(selected) != 8:
        raise ValueError(f"Action/direction lacks the requested eight phases: {opt.action} d{opt.direction:02d}")
    cell_w, cell_h = 300, 280
    sheet = Image.new("RGB", (cell_w * 4, cell_h * 2), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    rows = []
    for step in range(8):
        fraction = phases[step]
        record = selected[fraction]
        key = record["renderKey"]
        meta_path = candidate / "finished/meta" / f"{key}.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["schema"] != "hobilar-knight-target-finished-v1" or meta["renderKey"] != key:
            raise ValueError(f"Wrong finished target metadata: {key}")
        color_entry = meta["outputs"]["color"]
        color_path = candidate / "finished" / color_entry["file"]
        if sha256(color_path) != color_entry["sha256"]:
            raise ValueError(f"Finished color changed: {key}")
        sprite = Image.open(color_path).convert("RGBA")
        pivot = meta["croppedPivotBottomOrigin"]
        scale = 64 / job["settings"]["pixelsPerUnit"]
        local_pivot = (sprite.width * pivot[0] * scale, sprite.height * (1 - pivot[1]) * scale)
        sprite = sprite.resize((round(sprite.width * scale), round(sprite.height * scale)), Image.Resampling.LANCZOS)
        x0, y0 = (step % 4) * cell_w, (step // 4) * cell_h
        ax, ay = x0 + cell_w // 2, y0 + 239
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), outline=(80, 80, 80))
        draw.line((x0, ay, x0 + cell_w, ay), fill=(166, 166, 166))
        sheet.paste(sprite, (round(ax - local_pivot[0]), round(ay - local_pivot[1])), sprite)
        draw.ellipse((ax - 2, ay - 2, ax + 2, ay + 2), fill=(240, 75, 75))
        draw.text((x0 + 6, y0 + 5),
                  f"{opt.action} d{opt.direction:02d} phase {fraction.numerator}/{fraction.denominator}",
                  font=font, fill="white")
        draw.text((x0 + 6, y0 + 20), key, font=font, fill="white")
        rows.append({"phase": {"numerator": fraction.numerator, "denominator": fraction.denominator},
                     "renderKey": key,
                     "color": str(color_path), "colorSha256": color_entry["sha256"],
                     "finishedMetaSha256": sha256(meta_path)})
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    manifest.write_text(json.dumps({
        "schema": "hobilar-knight-finished-motion-review-v1",
        "candidate": str(candidate), "action": opt.action, "donorDirection": opt.direction,
        "pixelsPerUnitDisplayed": 64, "sheet": str(output), "sheetSha256": sha256(output),
        "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
