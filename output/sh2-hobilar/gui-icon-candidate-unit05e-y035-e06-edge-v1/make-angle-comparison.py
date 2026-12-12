from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "angle-comparison.png"
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
SMALL = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 12)

sources = [
    ("DE Knight reference", ROOT.parent / "ui-capacity-review/assets/knight.png"),
    ("Prior yaw 45 / elevation 12", ROOT / "gui-icon-candidate-unit05e-y045-e12-l050-rear-v1/hobilar-unit05e-y045-e12-l050-normal.png"),
    ("Corrected yaw 30 / elevation 7", ROOT / "gui-icon-candidate-unit05e-y030-e07-edge-v3/hobilar-unit05e-y030-e07-normal.png"),
    ("Corrected yaw 35 / elevation 6", ROOT / "gui-icon-candidate-unit05e-y035-e06-edge-v1/hobilar-unit05e-y035-e06-normal.png"),
]
canvas = Image.new("RGB", (840, 350), (194, 188, 170))
draw = ImageDraw.Draw(canvas)
draw.text((14, 9), "Hobilar Barracks portrait camera comparison (actual SH2 3D)", font=FONT, fill=(31, 28, 21))
for index, (label, path) in enumerate(sources):
    x = 10 + index * 207
    draw.text((x, 35), label, font=SMALL, fill=(32, 30, 24))
    icon = Image.open(path).convert("RGBA")
    if icon.size != (133, 220):
        raise ValueError(f"Unexpected portrait size {icon.size}: {path}")
    canvas.paste(icon, (x + 35, 59), icon)
    slot_x = x + 83
    slot_y = 274
    draw.rectangle((slot_x, slot_y, slot_x + 33, slot_y + 55), fill=(84, 89, 70), outline=(50, 53, 43))
    one = icon.resize((34, 56), Image.Resampling.LANCZOS)
    canvas.paste(one, (slot_x, slot_y), one)
draw.text((14, 333), "Bottom: complete silhouette at 34 × 56 logical Barracks icon size (1×)", font=SMALL, fill=(32, 30, 24))
canvas.save(OUT)
print(OUT)
