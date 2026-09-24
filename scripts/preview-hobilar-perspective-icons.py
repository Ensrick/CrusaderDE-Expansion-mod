"""Compare the full-spear Hobilar's orthographic and perspective icon cameras.

Offline art review only. Each icon uses a 133x296 source canvas, the same
34/133 on-card scale, a 34x82 bottom-aligned viewport, and the native Knight
as reference. This never changes UI/game files or the mounted world atlas.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
HOB = ROOT / "output/sh2-hobilar"
OUT = HOB / "gui-icon-perspective-review-unit05e-v1"
SCALE = 34 / 133
ENTRIES = [
    ("DE Knight", "native orthographic", ROOT / "output/ui-capacity-review/assets/knight.png"),
    ("Hobilar ortho", "y35/e6, no lens depth", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-ortho-full-canvas296-pad6-v1/hobilar-ortho-normal.png"),
    ("Perspective 43°", "d1400 · 45.82 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp43-full-canvas296-pad6-v1/hobilar-persp43-normal.png"),
    ("Perspective 53°", "d1100 · 36.00 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp53-full-canvas296-pad6-v1/hobilar-persp53-normal.png"),
    ("Perspective 66°", "d850 · 27.82 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp66-full-canvas296-pad6-v1/hobilar-persp66-normal.png"),
]
WIDE_OUT = HOB / "gui-icon-perspective-wide-review-unit05e-v1"
WIDE_ENTRIES = [
    ("DE Knight", "native orthographic", ROOT / "output/ui-capacity-review/assets/knight.png"),
    ("Hobilar ortho", "y35/e6, no lens depth", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-ortho-full-canvas300-pad6-v1/hobilar-ortho-normal.png"),
    ("Perspective 66°", "d850 · 27.82 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp66-full-canvas300-pad6-v1/hobilar-persp66-normal.png"),
    ("Perspective 75°", "d716.82 · 23.46 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp75-full-canvas300-pad6-v1/hobilar-persp75-normal.png"),
    ("Perspective 80°", "d655.51 · 21.45 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp80-full-canvas300-pad6-v1/hobilar-persp80-normal.png"),
    ("Perspective 85°", "d600.26 · 19.64 mm", HOB / "gui-icon-candidate-unit05e-idle-y035-e06-persp85-full-canvas300-pad6-v1/hobilar-persp85-normal.png"),
]


def fit_card(source: Image.Image) -> Image.Image:
    card = Image.new("RGBA", (34, 82), (83, 89, 70, 255))
    draw = ImageDraw.Draw(card)
    draw.rectangle((0, 0, 33, 81), outline=(47, 48, 39, 255))
    size = (round(source.width * SCALE), round(source.height * SCALE))
    picture = source.resize(size, Image.Resampling.LANCZOS)
    card.alpha_composite(picture, ((34 - picture.width) // 2, 82 - picture.height))
    return card


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wide", action="store_true", help="Compare the requested 75/80/85 degree lenses")
    opt = parser.parse_args()
    entries, out = (WIDE_ENTRIES, WIDE_OUT) if opt.wide else (ENTRIES, OUT)
    out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
    title_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 19)
    icons = [(title, detail, Image.open(path).convert("RGBA"))
             for title, detail, path in entries]
    tallest = max(icon.height for _, _, icon in icons)
    sheet = Image.new("RGB", (16 + 194 * len(icons), 780), (204, 199, 180))
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 10), "Hobilar camera comparison: full native spear, yaw +35°, elevation 6°",
              font=title_font, fill=(28, 27, 22))
    draw.text((16, 38), "Same 121px source silhouette width and foot baseline; lens changes front/rump depth",
              font=font, fill=(28, 27, 22))
    for i, (title, detail, icon) in enumerate(icons):
        x = 16 + i * 194
        draw.text((x, 67), title, font=font, fill=(28, 27, 22))
        draw.text((x, 87), detail, font=font, fill=(45, 42, 34))
        # Source-height bay, bottom aligned like the Barracks card.
        bay = Image.new("RGB", (133, tallest), (169, 166, 148))
        bay.paste(icon, ((133 - icon.width) // 2, tallest - icon.height), icon)
        sheet.paste(bay, (x + 21, 117))
        card = fit_card(icon)
        enlarged = card.resize((136, 328), Image.Resampling.NEAREST)
        sheet.paste(enlarged.convert("RGB"), (x + 19, 432))
        draw.text((x + 44, 762), "34×82 at 4×", font=font, fill=(28, 27, 22))
    sheet.save(out / "perspective-comparison.png")

    one = Image.new("RGB", (16 + 123 * len(icons), 122), (204, 199, 180))
    small = ImageDraw.Draw(one)
    small.text((10, 4), "True 1× 34×82 card view", font=font, fill=(28, 27, 22))
    for i, (title, _, icon) in enumerate(icons):
        x = 11 + 123 * i
        one.paste(fit_card(icon).convert("RGB"), (x, 29))
        small.text((x + 38, 65), title.replace("Perspective ", "P ").replace("Hobilar ", "H "),
                   font=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11),
                   fill=(28, 27, 22))
    one.save(out / "perspective-comparison-actual-1x.png")
    print(out)


if __name__ == "__main__":
    main()
