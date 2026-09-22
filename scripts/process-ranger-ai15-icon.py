"""Prepare the AI-adjusted Ranger render as a native-scale Barracks icon.

Only writes review assets under output/ranger-user-icon. The high-resolution
source remains untouched. Uses the established native-inspired silhouette and
hover treatment from process-ranger-user-icon.py.
"""

from __future__ import annotations

import json
from pathlib import Path
import runpy

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/ranger-user-icon"
SOURCE = ROOT / "ui-research/DerivedSources/ranger-ai15-raw.png"
helpers = runpy.run_path(str(ROOT / "scripts/process-ranger-user-icon.py"))
native_icon = helpers["native_icon"]
checker = helpers["checker"]
sha256 = helpers["sha256"]


def clean_alpha(source: Image.Image) -> Image.Image:
    rgba = np.asarray(source.convert("RGBA"), dtype=np.uint8).copy()
    alpha = rgba[:, :, 3].astype(np.int32)
    # ImageGen left isolated, brightly colored 1..15-alpha pixels outside the
    # subject. Remove them and gently remap the remaining antialiased edge.
    alpha = np.where(alpha < 16, 0, np.rint((alpha - 16) * 255 / 239))
    rgba[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    rgba[rgba[:, :, 3] == 0, :3] = 0
    result = Image.fromarray(rgba, "RGBA")
    assert result.getchannel("A").getbbox() == (190, 10, 944, 1446)
    return result


def review(master: Image.Image, normal: Image.Image, hover: Image.Image) -> None:
    # At source resolution, an ordinary checker reveals any surviving edge
    # fringe. This is diagnostic only; neither background is baked into art.
    checked = Image.new("RGB", master.size)
    checker(checked, 28)
    checked.paste(master, (0, 0), master)
    checked.save(OUT / "ranger-ai15-checker-review.png")

    archer = Image.open(ROOT / "output/ui-capacity-review/assets/archer.png").convert("RGBA")
    swordsman = Image.open(ROOT / "output/ui-capacity-review/assets/swordsman.png").convert("RGBA")
    old = Image.open(ROOT / "ui-research/DerivedSources/ranger-level-old-barracks.png").convert("RGBA")
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
    small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 10)
    boxes = [
        ("Archer", archer, (27, 61)),
        ("Swordsman", swordsman, (27, 51)),
        ("Old Ranger", old, (30, 53)),
        ("New Ranger", normal, (26, 48)),
        ("Hover", hover, (26, 48)),
    ]
    sheet = Image.new("RGB", (1120, 470), (173, 164, 143))
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 12), "Barracks portraits at current rounded logical size, smoothly enlarged 5×", font=font,
              fill=(31, 27, 20))
    strip = Image.new("RGB", (580, 163), (173, 164, 143))
    sd = ImageDraw.Draw(strip)
    sd.text((9, 7), "Actual 1× logical size", font=font, fill=(31, 27, 20))
    for i, (label, art, box) in enumerate(boxes):
        x = 13 + i * 222
        draw.rectangle((x, 46, x + 210, 415), fill=(95, 101, 78), outline=(52, 52, 37), width=2)
        draw.text((x + 8, 53), label, font=font, fill=(243, 232, 203))
        fitted = art.copy()
        fitted.thumbnail(box, Image.Resampling.LANCZOS)
        enlarged = fitted.resize((fitted.width * 5, fitted.height * 5), Image.Resampling.LANCZOS)
        foot_lift = 3.6 if i >= 3 else 0
        sheet.paste(enlarged, (x + (210 - enlarged.width) // 2,
                               round(383 - enlarged.height - foot_lift * 5)), enlarged)
        draw.text((x + 9, 438), f"{box[0]}×{box[1]} logical" + ("; foot +3.6" if foot_lift else ""),
                  font=small, fill=(31, 27, 20))

        sx = 8 + i * 114
        sd.rectangle((sx, 33, sx + 109, 145), fill=(95, 101, 78), outline=(52, 52, 37))
        strip.paste(fitted, (sx + (109 - fitted.width) // 2,
                             round(122 - fitted.height - foot_lift)), fitted)
        sd.text((sx + 3, 129), label, font=small, fill=(243, 232, 203))
    sheet.save(OUT / "ranger-ai15-native-comparison.png")
    strip.save(OUT / "ranger-ai15-actual-1x.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = Image.open(SOURCE)
    assert raw.size == (1086, 1448) and raw.mode == "RGBA"
    clean = clean_alpha(raw)
    clean_path = OUT / "ranger-ai15-transparent-master.png"
    clean.save(clean_path)
    # Match the downloaded 896×1200 portrait resolution for future manual QA.
    matching_path = OUT / "ranger-ai15-transparent-896x1200.png"
    clean.resize((896, 1200), Image.Resampling.LANCZOS).save(matching_path)
    normal, hover, icon_proof = native_icon(clean)
    normal_path = OUT / "ranger-ai15-barracks.png"
    hover_path = OUT / "ranger-ai15-barracks-hover.png"
    normal.save(normal_path)
    hover.save(hover_path)
    review(clean, normal, hover)
    paths = [clean_path, matching_path, normal_path, hover_path,
             OUT / "ranger-ai15-checker-review.png",
             OUT / "ranger-ai15-native-comparison.png",
             OUT / "ranger-ai15-actual-1x.png"]
    proof = {
        "source": str(SOURCE), "sourceSHA256": sha256(SOURCE),
        "generation": "built-in image_gen edit of the user's 896x1200 Ranger portrait with the true 15-degree render as camera reference",
        "alphaCleanup": "zero source alpha <16 and linearly remap 16..255; original RGB retained for visible pixels",
        "icon": icon_proof,
        "runtimeLogicalBoxApprox": [25.8, 47.9],
        "runtimeFootLiftLogical": 3.6,
        "comparisonRounding": "26x48 icon raster; native portraits rounded from common 34/133 scale",
        "outputs": {p.name: {"path": str(p), "sha256": sha256(p),
                             "size": list(Image.open(p).size)} for p in paths},
        "installationManifest": str(ROOT / "output/ranger-ai15-icon-installed.json"),
    }
    (OUT / "ranger-ai15-provenance.json").write_text(json.dumps(proof, indent=2), encoding="utf8")
    print(json.dumps(proof["outputs"], indent=2))


if __name__ == "__main__":
    main()
