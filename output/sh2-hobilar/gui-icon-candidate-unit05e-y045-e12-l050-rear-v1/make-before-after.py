from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "gui-icon-candidate-v2-upright-y300-p4/hobilar-v2-y300-normal.png"
NEW = Path(__file__).resolve().parent / "hobilar-unit05e-y045-e12-l050-normal.png"
KNIGHT = ROOT.parent / "ui-capacity-review/assets/knight.png"
OUT = Path(__file__).resolve().parent / "before-after-native-comparison.png"
font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
canvas = Image.new("RGB", (622, 420), (194, 188, 170))
draw = ImageDraw.Draw(canvas)
draw.text((22, 12), "Hobilar Barracks icon: installed source vs lower-angle candidate", font=font, fill=(31, 28, 21))
for index, (label, path) in enumerate((("Installed y300/e30", OLD), ("Candidate y45/e12", NEW), ("DE Knight reference", KNIGHT))):
    icon = Image.open(path).convert("RGBA")
    x = 35 + index * 195
    draw.text((x, 50), label, font=small, fill=(32, 30, 24))
    canvas.paste(icon, (x + 30, 74), icon)
    draw.rectangle((x + 71, 314, x + 105, 396), fill=(84, 89, 70), outline=(50, 53, 43))
    one = icon.resize((34, 56), Image.Resampling.LANCZOS)
    canvas.paste(one, (x + 71, 340), one)
draw.text((16, 400), "Lower row: 34x82 logical Barracks slot, icons shown at 1x", font=small, fill=(32, 30, 24))
canvas.save(OUT)
print(OUT)
