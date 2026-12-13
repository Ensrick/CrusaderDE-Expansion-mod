from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SH2 = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "front-side-pose-comparison.png"
font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)
entries = [
    ("DE Knight", SH2.parent / "ui-capacity-review/assets/knight.png"),
    ("Native idle front", SH2 / "gui-icon-candidate-unit05e-native-idle-d00-reference-pad8/hobilar-native-idle-d00-normal.png"),
    ("Native idle +45", SH2 / "gui-icon-candidate-unit05e-native-idle-d01-reference-pad8/hobilar-native-idle-d01-normal.png"),
    ("Portrait +35/e6 p8", SH2 / "gui-icon-candidate-unit05e-idle-y035-e06-flag075-z175-fov850-pad8-v2/hobilar-unit05e-idle-y035-e06-normal.png"),
    ("Portrait +45/e8 p8", SH2 / "gui-icon-candidate-unit05e-idle-y045-e08-flag075-z175-ortho1133-pad8-v1/hobilar-unit05e-idle-y045-e08-normal.png"),
    ("Portrait +45/e8 p3", SH2 / "gui-icon-candidate-unit05e-idle-y045-e08-flag075-z175-ortho1133-pad3-v1/hobilar-unit05e-idle-y045-e08-normal.png"),
]
canvas = Image.new("RGB", (1090, 350), (194, 188, 170))
draw = ImageDraw.Draw(canvas)
draw.text((12, 8), "Hobilar Barracks: neutral riding pose, shield side and complete horse", font=font, fill=(28, 26, 20))
for i, (label, path) in enumerate(entries):
    x = 10 + i * 180
    draw.text((x, 38), label, font=small, fill=(29, 27, 22))
    icon = Image.open(path).convert("RGBA")
    if icon.size != (133, 220):
        raise ValueError(f"Unexpected icon size {icon.size}: {path}")
    canvas.paste(icon, (x + 22, 60), icon)
    draw.rectangle((x + 72, 283, x + 105, 338), fill=(84, 89, 70), outline=(50, 53, 43))
    one = icon.resize((34, 56), Image.Resampling.LANCZOS)
    canvas.paste(one, (x + 72, 283), one)
canvas.save(OUT)
print(OUT)
