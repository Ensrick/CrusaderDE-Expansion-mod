"""Offline angle comparison at the same Barracks slot scale; no live assets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[2]
out = Path(__file__).resolve().parent
font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 18)
small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
sheet = Image.new('RGB', (1000, 600), '#b5af9c')
d = ImageDraw.Draw(sheet)
d.text((14, 12), 'Ranger Barracks portrait elevation: identical donor frame and lighting', font=font, fill='#29291e')
d.text((14, 42), 'All Ranger views: front yaw 0°, attack_front_01 0.30 s. Actual 3D render; no AI.', font=small, fill='#29291e')
sources = [
    ('0° current', root / 'output/ranger-barracks-level/front_level0-red.png'),
    ('30°', out / 'front_elevation30-red.png'),
    ('35° requested', out / 'front_elevation35-red.png'),
    ('Native Swordsman', root / 'output/ui-capacity-review/assets/swordsman.png'),
]
for i, (label, path) in enumerate(sources):
    x = i * 250
    im = Image.open(path).convert('RGBA')
    d.text((x + 18, 87), label, font=font, fill='#29291e')
    full = im.copy()
    full.thumbnail((220, 390), Image.Resampling.LANCZOS)
    sheet.paste(full, (x + (250 - full.width) // 2, 125 + 390 - full.height), full)
    # Fit each complete silhouette into the same 30 x 53 logical Ranger box.
    slot = im.copy()
    slot.thumbnail((60, 106), Image.Resampling.LANCZOS)
    sheet.paste(slot, (x + (250 - slot.width) // 2, 455 + 106 - slot.height), slot)
    d.text((x + 20, 565), f'source {im.width}×{im.height}', font=small, fill='#29291e')
d.text((14, 425), 'Large: complete source fitted into 220×390. Small: same 30×53 logical box at 2×.', font=small, fill='#29291e')
sheet.save(out / 'camera-angle-comparison.png')
