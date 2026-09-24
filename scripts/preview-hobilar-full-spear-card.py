"""Compare the SH2 Hobilar's half and full native spear in the real 34x82 card.

This is an offline layout mockup. It illustrates why the 133x284 source art
needs a ~73-logical-pixel Hobilar portrait and a rally control above the card;
it does not modify Noesis, Blender, the atlas, or the installed game.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
HOB = ROOT / "output/sh2-hobilar"
KNIGHT = ROOT / "output/ui-capacity-review/assets/knight.png"
PREVIOUS = (HOB / "gui-icon-candidate-unit05e-idle-y035-e06-native-shield2-pad6-v1"
            / "hobilar-unit05e-idle-y035-e06-native2-normal.png")
FULL = (HOB / "gui-icon-candidate-unit05e-idle-y035-e06-native-carry-full-canvas284-pad6-v2"
        / "hobilar-full-carry-normal.png")
OUT = (HOB / "gui-icon-candidate-unit05e-idle-y035-e06-native-carry-full-canvas284-pad6-v2"
       / "full-spear-card-comparison.png")
SCALE = 34 / 133
ZOOM = 5


def card(image: Image.Image, display_height: int, move_rally: bool,
         font: ImageFont.FreeTypeFont) -> Image.Image:
    view = Image.new("RGBA", (34, 108), (0, 0, 0, 0))
    draw = ImageDraw.Draw(view)
    draw.rectangle((0, 22, 33, 103), fill=(83, 89, 70, 255),
                   outline=(47, 48, 39, 255))
    factor = min(34 / image.width, display_height / image.height)
    size = (round(image.width * factor), round(image.height * factor))
    fit = image.resize(size, Image.Resampling.LANCZOS)
    view.alpha_composite(fit, ((34 - fit.width) // 2, 22 + 82 - fit.height))
    if move_rally:
        # Card-relative -22 puts the 19px control in the panel band above it.
        draw.rectangle((7, 1, 25, 19), fill=(112, 118, 87, 255),
                       outline=(60, 65, 45, 255))
        # Mark the old y1..20 card position: it would cover the spear tip.
        draw.rectangle((7, 23, 25, 41), outline=(166, 50, 45, 255))
    else:
        draw.rectangle((7, 23, 25, 41), fill=(112, 118, 87, 255),
                       outline=(60, 65, 45, 255))
    draw.text((10, 4 if move_rally else 26), "+", font=font,
              fill=(236, 228, 187, 255))
    return view


def main() -> None:
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
    title_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
    cases = [
        ("Native DE Knight", KNIGHT, round(220 * SCALE), False),
        ("Previous Hobilar", PREVIOUS, round(220 * SCALE), False),
        ("Full spear, old UI size", FULL, round(220 * SCALE), False),
        ("Full spear, tall UI", FULL, round(284 * SCALE), True),
    ]
    sheet = Image.new("RGB", (820, 690), (205, 199, 180))
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 10), "Hobilar full native spear: Barracks card at true logical scale, enlarged 5x",
              font=title_font, fill=(30, 27, 22))
    draw.text((20, 39), "34x82 portrait viewport; previous and full carry share the same feet baseline",
              font=font, fill=(30, 27, 22))
    for i, (label, path, height, move_rally) in enumerate(cases):
        x = 20 + i * 200
        draw.text((x, 75), label, font=font, fill=(26, 24, 19))
        image = Image.open(path).convert("RGBA")
        view = card(image, height, move_rally, font)
        enlarged = view.resize((34 * ZOOM, 108 * ZOOM), Image.Resampling.NEAREST)
        sheet.paste(enlarged, (x + 5, 108), enlarged)
        foot = f"34x{height} portrait" + (" / rally above" if move_rally else "")
        draw.text((x, 657), foot, font=font, fill=(28, 27, 22))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
