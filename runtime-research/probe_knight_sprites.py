"""Read installed DE Knight Sprite names and make local contact sheets for offline audit.

Use the bundled Python 3.12 (the local UnityPy/_brotli wheel is cp312):
  <python312> runtime-research/probe_knight_sprites.py --survey
  <python312> runtime-research/probe_knight_sprites.py --facings

Reads resources.assets only. Writes evidence under ignored output/native-knight-probe.
Never launches or interacts with the game process.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
import UnityPy  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


DEFAULT_ASSET = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition"
    r"\Stronghold Crusader Definitive Edition_Data\resources.assets"
)
PATTERN = re.compile(r"body_knight-(\d+)(x?)$")
SURVEY_NORMAL = [*range(0, 256, 32), *range(384, 976, 32), *range(1104, 1824, 32)]
SURVEY_ALT = [*range(0, 256, 32), *range(720, 976, 32)]
FACING_BASES = [0, 128, 384, 480, 576, 720, 848, 960, 1104, 1200, 1296, 1440, 1632, 1816]


def ranges(values):
    values = sorted(values)
    if not values:
        return []
    result, first, last = [], values[0], values[0]
    for value in values[1:]:
        if value != last + 1:
            result.append([first, last])
            first = value
        last = value
    result.append([first, last])
    return result


def make_sheet(path, keys, objects, cols=8):
    cell_w, cell_h = 172, 198
    rows = (len(keys) + cols - 1) // cols
    canvas = Image.new("RGB", (cell_w * cols, cell_h * rows), (110, 109, 106))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 15)
    metadata = []
    for n, key in enumerate(keys):
        x, y = (n % cols) * cell_w, (n // cols) * cell_h
        sprite = objects.get(key)
        if sprite is None:
            draw.text((x + 8, y + 8), key + " absent", font=font, fill="yellow")
            continue
        image = sprite.read().image.convert("RGBA")
        image.thumbnail((cell_w - 10, cell_h - 28), Image.Resampling.LANCZOS)
        x_pos = x + (cell_w - image.width) // 2
        y_pos = y + cell_h - 25 - image.height
        canvas.paste(image, (x_pos, y_pos), image)
        draw.text((x + 5, y + cell_h - 22), key.replace("body_knight-", ""), font=font, fill="white")
        metadata.append({"name": key, "thumbSize": list(image.size)})
    canvas.save(path)
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resources", type=Path, default=DEFAULT_ASSET)
    parser.add_argument("--output", type=Path, default=ROOT / "output/native-knight-probe")
    parser.add_argument("--survey", action="store_true")
    parser.add_argument("--facings", action="store_true")
    parser.add_argument("--all-phases", action="store_true",
                        help="One native-facing frame per 8-index group, split by actual asset range")
    args = parser.parse_args()
    env = UnityPy.load(str(args.resources))
    objects = {}
    normal, alternate = [], []
    for obj in env.objects:
        if obj.type.name != "Sprite":
            continue
        name = obj.peek_name()
        match = PATTERN.fullmatch(name)
        if match is None:
            continue
        objects[name] = obj
        (alternate if match.group(2) else normal).append(int(match.group(1)))
    report = {
        "source": str(args.resources),
        "sourceSha256": hashlib.sha256(args.resources.read_bytes()).hexdigest().upper(),
        "normalCount": len(normal), "normalRanges": ranges(normal),
        "alternateCount": len(alternate), "alternateRanges": ranges(alternate),
        "totalKnightSprites": len(objects),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    if args.survey:
        report["surveyNormal"] = make_sheet(args.output / "knight-primary-survey.png",
                                            [f"body_knight-{i}" for i in SURVEY_NORMAL], objects)
        report["surveyAlternate"] = make_sheet(args.output / "knight-alternate-survey.png",
                                               [f"body_knight-{i}x" for i in SURVEY_ALT], objects)
    if args.facings:
        for base in FACING_BASES:
            keys = [f"body_knight-{base + i}" for i in range(8)]
            make_sheet(args.output / f"knight-facing-{base:04d}.png", keys, objects)
    if args.all_phases:
        for label, available, suffix in (("primary", normal, ""), ("alternate", alternate, "x")):
            for first, last in ranges(available):
                keys = [f"body_knight-{index}{suffix}" for index in range(first, last + 1, 8)]
                make_sheet(args.output / f"knight-{label}-{first:04d}-{last:04d}-phases.png",
                           keys, objects)
    (args.output / "sprite-name-coverage.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("survey")}, indent=2))


if __name__ == "__main__":
    main()
