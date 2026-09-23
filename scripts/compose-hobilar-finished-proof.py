"""Show finished Hobilar sprite/shadow and mask R on neutral gray for review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    opt = p.parse_args()
    directory = opt.directory.resolve()
    manifest = json.loads((directory / "frames.json").read_text(encoding="utf-8"))
    frames = manifest["frames"]
    cell_w, cell_h, header, scale = 440, 400, 26, 2
    sheet = Image.new("RGB", (cell_w * len(frames), (cell_h + header) * 2), "#686e66")
    draw = ImageDraw.Draw(sheet)
    for col, frame in enumerate(frames):
        with Image.open(directory / frame["image"]) as source:
            sprite = source.convert("RGBA").resize((source.width * scale, source.height * scale), Image.Resampling.NEAREST)
        with Image.open(directory / frame["mask"]) as source:
            mask = source.convert("RGBA").resize((source.width * scale, source.height * scale), Image.Resampling.NEAREST)
        x = col * cell_w + (cell_w - sprite.width) // 2
        y = header + (cell_h - sprite.height) // 2
        base = Image.new("RGBA", sprite.size, "#888b83")
        base.alpha_composite(sprite)
        sheet.paste(base.convert("RGB"), (x, y))
        draw.text((col * cell_w + 8, 7), frame["key"] + "  color + projected shadow", fill="white")
        # Show team selection with the original mask alpha so edges are inspectable.
        mask_preview = Image.new("RGBA", mask.size, "#888b83")
        red = Image.new("RGBA", mask.size, (255, 28, 28, 0))
        red.putalpha(mask.getchannel("R"))
        mask_preview.alpha_composite(red)
        x2 = col * cell_w + (cell_w - mask.width) // 2
        y2 = cell_h + header * 2 + (cell_h - mask.height) // 2
        sheet.paste(mask_preview.convert("RGB"), (x2, y2))
        draw.text((col * cell_w + 8, cell_h + header + 7), "team mask R (front cross + cloth pennant)", fill="white")
    target = directory / "review-sheet.png"
    if target.exists():
        raise FileExistsError(target)
    sheet.save(target)
    print(target)


if __name__ == "__main__":
    main()
