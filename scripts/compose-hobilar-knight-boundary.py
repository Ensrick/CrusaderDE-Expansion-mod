"""Make a ground-pivot aligned same-facing state-3 boundary contact sheet."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boundary_output", type=Path)
    opt = parser.parse_args()
    folder = opt.boundary_output.resolve()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != "hobilar-knight-state3-boundary-proof-v1":
        raise ValueError("Wrong boundary proof schema")
    rows = manifest["rows"]
    if [x["sprite"] for x in rows] != [f"body_knight-{n}" for n in (568, 575, 576, 583, 591)]:
        raise ValueError("Boundary sheet must contain exactly the five diagnostic target slots")
    cell_w, cell_h = 270, 300
    sheet = Image.new("RGB", (cell_w * 5, cell_h), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, row in enumerate(rows):
        path = folder / row["image"]
        if sha256(path) != row["sha256"]:
            raise ValueError(f"Boundary image changed: {path}")
        image = Image.open(path).convert("RGBA")
        bounds = image.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError(f"Blank boundary image: {path}")
        full_w, full_h = image.size
        image = image.crop(bounds)
        pivot = row["pivotBottomOrigin"]
        local_pivot = (pivot[0] * full_w - bounds[0], (1 - pivot[1]) * full_h - bounds[1])
        scale = 64 / 82
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        local_pivot = (local_pivot[0] * scale, local_pivot[1] * scale)
        x0 = index * cell_w
        ax, ay = x0 + cell_w // 2, 249
        draw.rectangle((x0, 0, x0 + cell_w - 1, cell_h - 1), outline=(80, 80, 80))
        draw.line((x0, ay, x0 + cell_w, ay), fill=(166, 166, 166))
        sheet.paste(image, (round(ax - local_pivot[0]), round(ay - local_pivot[1])), image)
        draw.ellipse((ax - 2, ay - 2, ax + 2, ay + 2), fill=(240, 75, 75))
        label = manifest["labels"][index]
        draw.text((x0 + 6, 5), label, font=font, fill="white")
        draw.text((x0 + 6, 20), f"{row['donorClip']} d{row['donorDirection']:02d}", font=font, fill="white")
        fraction = row["targetPhaseFraction"]
        draw.text((x0 + 6, 35), f"phase {fraction['numerator']}/{fraction['denominator']}", font=font, fill="white")
    path = folder / "state3-guard-attack-boundary-ppu64.png"
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main()
