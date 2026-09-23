"""Compose labeled offline Men-at-Arms motion GIFs and a contact sheet from rendered frames.

Run: py -3.13 scripts/maa_actions_review.py --input output/shc2-men-at-arms/action-proofs-v1
This never runs Blender or the game. It verifies rendered hashes before composing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def font(size: int):
    path = Path("C:/Windows/Fonts/segoeui.ttf")
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default()


def make_panel(image: Image.Image, label: str, note: str) -> Image.Image:
    image = image.convert("RGBA")
    background = Image.new("RGB", (image.width, image.height + 52), (78, 83, 79))
    checker = Image.new("RGBA", image.size, (122, 126, 116, 255))
    checker.alpha_composite(image)
    background.paste(checker.convert("RGB"), (0, 34))
    draw = ImageDraw.Draw(background)
    draw.text((8, 6), label, font=font(16), fill=(255, 255, 255))
    draw.text((8, background.height - 16), note, font=font(11), fill=(238, 238, 238))
    return background


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, default=ROOT / "output/shc2-men-at-arms/action-proofs-v1")
    args = ap.parse_args()
    source = args.input.resolve()
    manifest_path = source / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest["actions"]:
        raise ValueError("No rendered actions")
    reviews = []
    sheet_rows = []
    for action in manifest["actions"]:
        frames = []
        for row in action["frames"]:
            path = source / row["image"]
            if sha256(path) != row["sha256"]:
                raise ValueError("Changed or missing render: " + str(path))
            frames.append(Image.open(path).convert("RGBA"))
        if not frames or len({im.size for im in frames}) != 1:
            raise ValueError("Inconsistent action images: " + action["name"])
        name = action["name"]
        label = ("Draw sword (post-release)" if name == "draw_sword" else
                 name.replace("_", " ").title())
        panels = [make_panel(image, label + " — " + action["loadout"],
                             f"Offline {row['phase']}; t={row['seconds']:.2f}s; shield attached")
                  for image, row in zip(frames, action["frames"])]
        # Stab entry/exit blends have denser samples than the native middle.
        # Preserve the recorded timeline instead of forcing a uniform GIF rate.
        times = [float(row["seconds"]) for row in action["frames"]]
        if times[0] != 0 or any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("Action timeline must start at zero and strictly increase: " + name)
        delays = [max(40, round(1000 * (b - a) / 10) * 10) for a, b in zip(times, times[1:])]
        # The endpoint represents a settled pose, not another entire motion
        # interval. Hold it briefly, then loop to the first frame.
        delays.append(min(100, delays[-1]))
        target = source / f"{name}-offline.gif"
        panels[0].save(target, save_all=True, append_images=panels[1:], duration=delays,
                       loop=0, optimize=False, disposal=2)
        reviews.append({"action": name, "gif": target.name, "sha256": sha256(target),
                        "displayedMillisecondsPerFrame": delays})
        picks = [0, round((len(panels) - 1) * 0.25), round((len(panels) - 1) * 0.5),
                 round((len(panels) - 1) * 0.75), len(panels) - 1]
        sheet_rows.append((name, [panels[i] for i in picks]))
    width, height = sheet_rows[0][1][0].size
    contact = Image.new("RGB", (width * 5, height * len(sheet_rows)), (70, 75, 72))
    for y, (_name, panels) in enumerate(sheet_rows):
        for x, panel in enumerate(panels):
            contact.paste(panel, (x * width, y * height))
    target = source / "maa-actions-contact.png"
    contact.save(target)
    report = {"inputManifest": manifest_path.name, "inputManifestSha256": sha256(manifest_path),
              "offlineOnly": True, "contact": target.name, "contactSha256": sha256(target),
              "gifs": reviews}
    (source / "review-manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"contact": str(target), "gifs": [str(source / row["gif"]) for row in reviews]}, indent=2))


if __name__ == "__main__":
    main()
