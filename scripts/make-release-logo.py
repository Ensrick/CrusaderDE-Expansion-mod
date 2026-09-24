"""REL-01: build the 64x64 SHCDE-SE mod logo from an existing, already-approved GUI image.

SE 2.8.0 GameAssetModManager looks for Override/Assets/GUI/Sprites/{GUID}.png inside the plugin
folder and otherwise logs "Mod has no sprite logo at [...]" (see the Workshop mod creation guide:
64x64 PNG, filename = GUID). No new art is authored here: the source is scaled to fit, centred
and padded with transparency, so its proportions are kept.

Usage: py -3 scripts/make-release-logo.py <source.png> <out.png> [--size 64]
"""
import argparse
import hashlib
import json

from PIL import Image


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('out')
    parser.add_argument('--size', type=int, default=64)
    args = parser.parse_args()

    image = Image.open(args.source).convert('RGBA')
    box = image.getbbox()  # trim fully transparent margins before fitting
    if box:
        image = image.crop(box)
    scale = min(args.size / image.width, args.size / image.height)
    fitted = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                          Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', (args.size, args.size), (0, 0, 0, 0))
    canvas.paste(fitted, ((args.size - fitted.width) // 2, (args.size - fitted.height) // 2), fitted)
    canvas.save(args.out, optimize=True)
    with open(args.out, 'rb') as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    print(json.dumps({'logo': args.out, 'size': [args.size, args.size], 'source': args.source, 'sha256': digest}))


if __name__ == '__main__':
    main()
