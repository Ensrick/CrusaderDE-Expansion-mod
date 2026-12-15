"""Arrange guarded Knight pose renders into labelled QA contact sheets.

The contact sheets are diagnostics only; they are not game sprites or atlases.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size: int):
    for name in ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"):
        if Path(name).is_file():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def build(game: str, folder: Path, plan: dict) -> Path:
    actions = plan["games"][game]["actions"]
    sample = Image.open(folder / f"{game.lower()}-footAttack-00.png")
    width = sample.width
    height = sample.height
    caption_h, title_h, margin = 35, 54, 20
    cell_w, cell_h = width + 12, height + caption_h
    row_h = title_h + cell_h + 12
    canvas = Image.new("RGB", (margin * 2 + cell_w * 5,
                               margin * 2 + row_h * 4), (31, 33, 39))
    draw = ImageDraw.Draw(canvas)
    title_font = font(19)
    caption_font = font(15)
    for row, action in enumerate(("footAttack", "mountedAttack", "mount", "dismount")):
        spec = actions[action]
        top = margin + row * row_h
        label = {"footAttack": "Foot attack", "mountedAttack": "Mounted attack",
                 "mount": "Mount", "dismount": "Dismount (reversed mount frames)"}[action]
        draw.text((margin, top), f"{game}  |  {label}  |  {spec['clip']}",
                  fill=(238, 238, 241), font=title_font)
        if action in ("footAttack", "mountedAttack"):
            draw.text((margin, top + 27), spec["sampleBasis"],
                      fill=(182, 186, 193), font=caption_font)
        for index, seconds in enumerate(spec["sampleSeconds"]):
            source_action = "mount" if action == "dismount" else action
            source_index = 4 - index if action == "dismount" else index
            image_path = folder / f"{game.lower()}-{source_action}-{source_index:02}.png"
            with Image.open(image_path) as opened:
                img = opened.convert("RGBA")
                x = margin + index * cell_w + 6
                y = top + title_h
                canvas.paste(img, (x, y), img)
            draw.text((x + 4, y + height + 5), f"{index + 1}: {seconds:.3f} s",
                      fill=(225, 226, 230), font=caption_font)
        draw.line((margin, top + row_h - 3, canvas.width - margin, top + row_h - 3),
                  fill=(75, 79, 88), width=1)
    out = folder / f"{game.lower()}-motion-contact-sheet.png"
    canvas.save(out)
    return out


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: py -3.13 scripts/compose-knight-donor-motion.py OUTPUT_DIR")
    folder = Path(sys.argv[1]).resolve()
    plan = json.loads((folder / "motion-plan.json").read_text(encoding="utf-8"))
    if not (folder / "motion-render-manifest.json").is_file():
        raise SystemExit("Motion render manifest missing; renderer did not finish")
    for game in ("SHC2", "SH3"):
        print(build(game, folder, plan))


if __name__ == "__main__":
    main()
