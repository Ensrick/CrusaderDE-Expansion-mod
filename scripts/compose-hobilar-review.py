"""Arrange two headless Hobilar renders on a neutral review sheet.

This script only creates a review image. It does not modify the transparent
renders, source texture, sprite atlases, or installed game files.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "output" / "sh2-hobilar" / "candidates"


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = Path(r"C:\Windows\Fonts\segoeui.ttf")
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default()


def place(canvas: Image.Image, source: Path, box: tuple[int, int, int, int], crop_torso: bool, upscale: bool = False) -> None:
    with Image.open(source) as input_image:
        rgba = input_image.convert("RGBA")
        bounds = rgba.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError(f"Render is empty: {source}")
        l, t, r, b = bounds
        if crop_torso:
            b = t + round((b - t) * 0.53)
        margin = 22
        image = rgba.crop((max(l - margin, 0), max(t - margin, 0), min(r + margin, rgba.width), min(b + margin, rgba.height)))
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    if upscale:
        factor = min(width / image.width, height / image.height)
        image = image.resize((round(image.width * factor), round(image.height * factor)), Image.Resampling.LANCZOS)
    else:
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
    x = left + (width - image.width) // 2
    y = top + (height - image.height) // 2
    canvas.alpha_composite(image, (x, y))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mounted", type=Path, default=CANDIDATES / "mounted-red-exposure0-v2-20260922-red.png")
    parser.add_argument("--front", type=Path, default=CANDIDATES / "rider-front-exposure0-v2-20260922-red.png")
    parser.add_argument("--out", type=Path, default=CANDIDATES / "hobilar-coat-v2-exposure0-review.png")
    parser.add_argument("--title", default="Hobilar · 3D candidate · red team-color simulation")
    parser.add_argument("--mounted-caption", default="Mounted 3/4 · white tabard")
    parser.add_argument("--front-caption", default="Front detail · separate cross mask")
    parser.add_argument("--upscale", action="store_true", help="Fit source render to each review panel")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite review image: {args.out}")
    canvas = Image.new("RGBA", (1600, 920), (117, 113, 104, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((38, 104, 782, 838), radius=24, fill=(144, 139, 127, 255))
    draw.rounded_rectangle((818, 104, 1562, 838), radius=24, fill=(144, 139, 127, 255))
    draw.text((52, 27), args.title, fill=(248, 246, 239), font=font(39))
    place(canvas, args.mounted, (58, 120, 762, 821), crop_torso=False, upscale=args.upscale)
    place(canvas, args.front, (838, 120, 1542, 821), crop_torso=True, upscale=args.upscale)
    draw.text((60, 850), args.mounted_caption, fill=(243, 241, 234), font=font(27))
    draw.text((840, 850), args.front_caption, fill=(243, 241, 234), font=font(27))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()
