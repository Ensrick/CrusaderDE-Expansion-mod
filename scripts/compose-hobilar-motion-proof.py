"""Make a compact visual review sheet from the headless motion proof frames."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    directory = args.directory.resolve()
    manifest = json.loads((directory / "motion-proof.json").read_text(encoding="utf-8"))
    actions = [a for a in manifest["actions"] if a.get("frames")]
    cell_w, cell_h, title_h = 320, 320, 35
    sheet = Image.new("RGB", (cell_w * 3, (cell_h + title_h) * len(actions)), "#414141")
    draw = ImageDraw.Draw(sheet)
    for row, action in enumerate(actions):
        for col, frame in enumerate(action["frames"]):
            path = directory / frame
            with Image.open(path) as source:
                rgba = source.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, "#777777")
                bg.alpha_composite(rgba)
                sheet.paste(bg.convert("RGB"), (cell_w * col, (cell_h + title_h) * row + title_h))
            phase = (0, 50, 100)[col]
            draw.text((cell_w * col + 8, (cell_h + title_h) * row + 9),
                      f"{action['riderClip']} - {phase}%", fill="white")
    path = directory / "motion-proof-sheet.png"
    if path.exists():
        raise FileExistsError(path)
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main()
