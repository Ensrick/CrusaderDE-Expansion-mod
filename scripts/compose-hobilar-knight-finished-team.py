"""Make a read-only red/blue diagnostic sheet from finished Hobilar target sprites.

This approximates the DE team shader for visual QA. The frozen render, mask,
and metadata remain authoritative; this script never changes them or the game.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("hobilar_v2_review_tint", HERE / "compose-hobilar-v2-art-proof.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--action", default="lc_walk")
    parser.add_argument("--phase", default="0/1")
    parser.add_argument("--directions", default="0,1")
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    candidate, output = opt.candidate.resolve(), opt.out.resolve()
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError(output)
    phase = Fraction(opt.phase)
    directions = [int(part.strip()) for part in opt.directions.split(",")]
    if not directions or len(set(directions)) != len(directions) or any(not 0 <= d < 8 for d in directions):
        raise ValueError("Supply distinct directions in 0..7")

    job_path = candidate / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    plan_path = Path(job["plan"])
    if sha256(plan_path) != job["sourceHashes"]["plan"]["sha256"]:
        raise ValueError("Frozen plan SHA changed")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    cell_w, cell_h = 290, 250
    sheet = Image.new("RGB", (cell_w * 3, cell_h * len(directions)), (98, 101, 106))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    entries = []
    for row_index, direction in enumerate(directions):
        matches = [record for record in plan["records"]
                   if record["donorClip"] == opt.action and record["donorDirection"] == direction
                   and Fraction(record["targetPhaseFraction"]["numerator"],
                                record["targetPhaseFraction"]["denominator"]) == phase]
        if not matches or len({record["renderKey"] for record in matches}) != 1:
            raise ValueError(f"Missing or ambiguous exact pose: {opt.action} d{direction:02d} {phase}")
        key = matches[0]["renderKey"]
        meta_path = candidate / "finished" / "meta" / f"{key}.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta["schema"] != "hobilar-knight-target-finished-v1" or meta["renderKey"] != key:
            raise ValueError(f"Invalid finished metadata: {key}")
        color_entry, mask_entry = meta["outputs"]["color"], meta["outputs"]["mask"]
        color_path = candidate / "finished" / color_entry["file"]
        mask_path = candidate / "finished" / mask_entry["file"]
        if sha256(color_path) != color_entry["sha256"] or sha256(mask_path) != mask_entry["sha256"]:
            raise ValueError(f"Finished sprite SHA changed: {key}")
        base = Image.open(color_path).convert("RGBA")
        mask = Image.open(mask_path).convert("RGBA")
        if base.size != mask.size or base.getchannel("A").tobytes() != mask.getchannel("A").tobytes():
            raise ValueError(f"Beauty/mask alpha mismatch: {key}")
        if mask.getchannel("B").getextrema()[1] != 0:
            raise ValueError(f"Nonzero native mask blue channel: {key}")
        pivot = meta["croppedPivotBottomOrigin"]
        local_x = base.width * pivot[0]
        local_y = base.height * (1 - pivot[1])
        variants = [("neutral", base),
                    ("red diagnostic", review.tint(base, mask, review.PALETTE["red"])),
                    ("blue diagnostic", review.tint(base, mask, review.PALETTE["blue"]))]
        for column, (label, sprite) in enumerate(variants):
            x0, y0 = column * cell_w, row_index * cell_h
            sheet.paste(sprite, (round(x0 + cell_w / 2 - local_x),
                                 round(y0 + cell_h - 24 - local_y)), sprite)
            draw.text((x0 + 6, y0 + 6), f"{opt.action} d{direction:02d} phase {phase} · {label}",
                      fill=(245, 245, 245), font=font)
            draw.text((x0 + 6, y0 + 21), key, fill=(224, 224, 224), font=font)
        entries.append({"renderKey": key, "direction": direction, "phase": str(phase),
                        "finishedMetaSha256": sha256(meta_path),
                        "colorSha256": color_entry["sha256"], "maskSha256": mask_entry["sha256"],
                        "alphaIdentical": True, "maskBlueZero": True})
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    output.with_suffix(".json").write_text(json.dumps({
        "schema": "hobilar-knight-finished-team-review-v1", "kind": "diagnostic approximate team tint",
        "jobSha256": sha256(job_path), "planSha256": sha256(plan_path),
        "sheet": str(output), "sheetSha256": sha256(output), "rows": entries,
    }, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
