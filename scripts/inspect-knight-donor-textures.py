"""Make reproducible inspection sheets for the staged Knight donor DDS files.

Only format-converts installed donor textures into ignored local QA images.
This does not make a team-colour mask or a production sprite.
"""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "output/knight-donor-audit/local-source"
ITEMS = (
    ("SC2 Templar rider", "SHC2/textures/characters/knight_templar/knight_templar.colour.dds"),
    ("SC2 Templar horse", "SHC2/textures/characters/knight_horse/knight_templar_horse.colour.dds"),
    ("SH3 Champion rider", "SH3/textures/characters/knight/knight.colour.dds"),
    ("SH3 Champion horse", "SH3/textures/characters/knight_horse/knight_horse.colour.dds"),
    ("SH3 shield", "SH3/textures/props/weapon_shield.colour.dds"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sheet(images: list[tuple[str, Image.Image]], out: Path, alpha: bool) -> None:
    cols, rows, cell, margin, caption = 3, 2, 470, 16, 36
    bg = "#2b3037" if not alpha else "#f8f8f8"
    canvas = Image.new("RGB", (cols * (cell + margin) + margin,
                               rows * (cell + caption + margin) + margin), bg)
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    for i, (name, image) in enumerate(images):
        x = margin + (i % cols) * (cell + margin)
        y = margin + (i // cols) * (cell + caption + margin)
        resample = Image.Resampling.NEAREST if alpha else Image.Resampling.LANCZOS
        fit = ImageOps.contain(image, (cell, cell), resample)
        canvas.paste(fit, (x + (cell - fit.width) // 2, y + (cell - fit.height) // 2))
        draw.text((x, y + cell + 9), name, font=font,
                  fill="#222222" if alpha else "#eeeeee")
    canvas.save(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path,
                        default=ROOT / "output/knight-donor-audit/texture-audit-repro")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists():
        parser.error(f"Refusing to overwrite existing inspection candidate: {out}")
    out.mkdir(parents=True)
    diffuse, alphas, records = [], [], []
    binary_masks = {}
    for name, rel in ITEMS:
        path = SOURCE / rel
        if not path.is_file():
            raise FileNotFoundError(f"Stage Knight donor textures first: {path}")
        image = Image.open(path).convert("RGBA")
        alpha = image.getchannel("A")
        counts = alpha.histogram()
        selected = sum(counts[:128])
        binary_masks[rel] = [value < 128 for value in alpha.tobytes()]
        diffuse.append((name, image.convert("RGB")))
        alphas.append((name + " alpha<128", alpha.point(lambda value: 0 if value < 128 else 255).convert("RGB")))
        records.append({"label": name, "source": rel, "sourceSha256": sha256(path),
                        "width": image.width, "height": image.height,
                        "alphaBelow128": selected,
                        "alphaBelow128Percent": round(100 * selected / (image.width * image.height), 4)})
    sheet(diffuse, out / "diffuse-sheet.png", False)
    sheet(alphas, out / "alpha-sheet.png", True)
    sc2 = binary_masks[ITEMS[1][1]]
    sh3 = binary_masks[ITEMS[3][1]]
    overlap = sum(a and b for a, b in zip(sc2, sh3))
    union = sum(a or b for a, b in zip(sc2, sh3))
    report = {"scope": "DDS inspection only, no art approval", "alphaThreshold": 128,
              "sources": records, "horseAlphaIntersectionOverUnion": overlap / union,
              "outputs": {name: sha256(out / name) for name in ("diffuse-sheet.png", "alpha-sheet.png")}}
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{out}; horse mask IoU {overlap / union:.4%}")


if __name__ == "__main__":
    main()
