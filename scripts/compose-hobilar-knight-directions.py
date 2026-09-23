"""Ground-pivot aligned native Knight / SH2 Hobilar eight-facing visual audit.

The SH2 donor directions come from a fixed camera/light co-orbit render. Donor
images are resampled from PPU82 to native PPU64. No atlas or game data changes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "output/color-detail-review/native-military"
NATIVE_META = ROOT / "output/color-detail-review/native-military-metadata.json"


def prepared_donor(path: Path, pivot: list[float]) -> tuple[Image.Image, tuple[float, float]]:
    image = Image.open(path).convert("RGBA")
    width, height = image.size
    bounds = image.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError(f"Blank donor facing: {path}")
    image = image.crop(bounds)
    # Raw pivot is normalized in bottom-origin image coordinates. Preserve it
    # through crop and world-scale resampling; it can lie outside alpha bounds.
    px = pivot[0] * width - bounds[0]
    py = (1 - pivot[1]) * height - bounds[1]
    scale = 64 / 82
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    return image, (px * scale, py * scale)


def prepared_native(path: Path, pivot: dict) -> tuple[Image.Image, tuple[float, float]]:
    image = Image.open(path).convert("RGBA")
    return image, (image.width * pivot["x"], image.height * (1 - pivot["y"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direction_output", type=Path)
    opt = parser.parse_args()
    folder = opt.direction_output.resolve()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != "hobilar-eight-direction-proof-v1" or len(manifest["rows"]) != 8:
        raise ValueError("Expected exactly eight donor direction samples")
    mapping = manifest["candidateNativeFacingToDonorDirection"]
    if sorted(mapping) != list(range(8)):
        raise ValueError("Native/donor direction map is not a permutation")
    donor = {row["donorDirection"]: row for row in manifest["rows"]}
    metadata = json.loads(NATIVE_META.read_text(encoding="utf-8"))
    native = {record["name"]: record for record in metadata["sprites"]}
    cell_w, cell_h = 280, 290
    sheet = Image.new("RGB", (cell_w * 4, cell_h * 4), (118, 118, 118))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for facing in range(8):
        direction = mapping[facing]
        column = facing % 4
        band = facing // 4
        donor_row = donor[direction]
        native_name = f"body_knight-{facing}"
        pairs = [
            (f"DE {native_name}", *prepared_native(NATIVE / f"{native_name}.png", native[native_name]["pivot"])),
            (f"SH2 Hobilar donor d{direction:02d}", *prepared_donor(folder / donor_row["image"], donor_row["pivotBottomOrigin"])),
        ]
        for within_band, (label, sprite, pivot_px) in enumerate(pairs):
            row = 2 * band + within_band
            left = column * cell_w
            top = row * cell_h
            anchor_x = left + cell_w // 2
            anchor_y = top + 246
            draw.rectangle((left, top, left + cell_w - 1, top + cell_h - 1), outline=(80, 80, 80))
            draw.line((left, anchor_y, left + cell_w, anchor_y), fill=(166, 166, 166))
            sheet.paste(sprite, (round(anchor_x - pivot_px[0]), round(anchor_y - pivot_px[1])), sprite)
            draw.ellipse((anchor_x - 2, anchor_y - 2, anchor_x + 2, anchor_y + 2), fill=(240, 75, 75))
            draw.text((left + 8, top + 8), label, font=font, fill="white")
            draw.text((left + 8, top + 24), "displayed at native PPU64", font=font, fill="white")
    result = folder / "native-direction-comparison-ppu64.png"
    sheet.save(result)
    print(result)


if __name__ == "__main__":
    main()
