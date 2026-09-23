"""Make a compact contact sheet from a bounded Hobilar batch geometry sample."""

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
    manifest = json.loads((directory / "sample-manifest.json").read_text(encoding="utf-8"))
    frames = manifest["frames"]
    columns, tile, label_height = 4, 256, 28
    rows = (len(frames) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * tile, rows * (tile + label_height)), "#444444")
    draw = ImageDraw.Draw(sheet)
    for index, frame in enumerate(frames):
        x = index % columns * tile
        y = index // columns * (tile + label_height)
        with Image.open(directory / frame["image"]) as source:
            rgba = source.convert("RGBA").resize((tile, tile), Image.Resampling.LANCZOS)
        backing = Image.new("RGBA", rgba.size, "#737373")
        backing.alpha_composite(rgba)
        sheet.paste(backing.convert("RGB"), (x, y + label_height))
        draw.text((x + 5, y + 7), frame["key"], fill="white")
    out = directory / "sample-sheet.png"
    if out.exists():
        raise FileExistsError(out)
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
