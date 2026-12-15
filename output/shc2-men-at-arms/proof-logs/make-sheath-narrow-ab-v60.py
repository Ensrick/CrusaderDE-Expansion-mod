"""Compare approved sheath to narrower candidate at identical camera/pose."""

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sheath-narrow-front-full-v60"
CASES = (
    ("front", "sheath-plus10-clear-front-v56", "sheath-narrow-front-close-v62",
     (275, 270, 410, 640)),
    ("side", "sheath-plus10-clear-side-v55", "sheath-narrow-side-close-v63",
     (220, 225, 500, 640)),
)
FRAMES = (("idle", "frame_002.png"), ("walk", "frame_001.png"))


for view, before, after, crop in CASES:
    full = Image.new("RGB", (640 * 2, 640 * 2), (20, 20, 20))
    detail_width = (crop[2] - crop[0]) * 3
    detail_height = (crop[3] - crop[1]) * 3
    detail = Image.new("RGB", (detail_width * 2, detail_height * 2), (20, 20, 20))
    for row, (action, frame) in enumerate(FRAMES):
        for col, (stage, folder) in enumerate((("Before", before), ("Narrower", after))):
            source = Image.open(ROOT / folder / action / frame).convert("RGBA")
            full.paste(source, (col * 640, row * 640), source)
            cut = source.crop(crop).resize((detail_width, detail_height),
                                           Image.Resampling.NEAREST)
            detail.paste(cut, (col * detail_width, row * detail_height), cut)
            ImageDraw.Draw(full).text((col * 640 + 10, row * 640 + 10),
                                      f"{stage} - {action}", fill="white")
            ImageDraw.Draw(detail).text((col * detail_width + 8,
                                         row * detail_height + 8),
                                        f"{stage} - {action}", fill="white")
    full.save(OUT / f"{view}-idle-walk-ab-full.png")
    detail.save(OUT / f"{view}-idle-walk-ab-detail.png")
    print(view, "A/B contact sheets ready")
