"""Compose bounded exact-phase death and attack poses at native PPU64."""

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
    parser.add_argument("action_output", type=Path)
    opt = parser.parse_args()
    folder = opt.action_output.resolve()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != "hobilar-knight-action-strip-v1":
        raise ValueError("Wrong action-strip schema")
    rows = manifest["rows"]
    if len(rows) != 15 or [rows[i]["section"] for i in (0, 5, 10)] != [
            "death quarter", "death flank", "attack flank"]:
        raise ValueError("Expected 5 poses in each of 3 action sections")
    cell_w, cell_h = 330, 280
    sheet = Image.new("RGB", (cell_w * 5, cell_h * 3), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, row in enumerate(rows):
        path = folder / row["image"]
        if sha256(path) != row["sha256"]:
            raise ValueError(f"Action image changed: {path}")
        image = Image.open(path).convert("RGBA")
        bounds = image.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError(f"Blank action image: {path}")
        raw_w, raw_h = image.size
        image = image.crop(bounds)
        pivot = row["pivotBottomOrigin"]
        local = (pivot[0] * raw_w - bounds[0], (1 - pivot[1]) * raw_h - bounds[1])
        scale = 64 / 82
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        local = (local[0] * scale, local[1] * scale)
        x0 = (index % 5) * cell_w
        y0 = (index // 5) * cell_h
        ax, ay = x0 + cell_w // 2, y0 + 238
        draw.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), outline=(80, 80, 80))
        draw.line((x0, ay, x0 + cell_w, ay), fill=(166, 166, 166))
        sheet.paste(image, (round(ax - local[0]), round(ay - local[1])), image)
        draw.ellipse((ax - 2, ay - 2, ax + 2, ay + 2), fill=(240, 75, 75))
        frac = row["targetPhaseFraction"]
        draw.text((x0 + 6, y0 + 5), f"{row['section']} / {row['sprite']}", font=font, fill="white")
        draw.text((x0 + 6, y0 + 20),
                  f"phase {frac['numerator']}/{frac['denominator']} donor d{row['donorDirection']:02d}",
                  font=font, fill="white")
    path = folder / "death-attack-exact-phase-strip-ppu64.png"
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main()
