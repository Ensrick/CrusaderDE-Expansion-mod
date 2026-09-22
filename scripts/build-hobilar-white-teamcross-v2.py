"""Build a review-only SH2 Hobilar white-coat/team-cross texture candidate.

The source DDS alpha is specular data, not the team selection. Keep it byte-for-
byte unchanged. The separate L image is a UV-space team-tint selection to render
into SHCDE sprite mask.R later. All outputs stay in this ignored review folder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "output" / "sh2-hobilar"
DEFAULT_DDS = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2"
    r"\meshes\units\models\light_cavalry.dds"
)
TEXTURE = HERE / "light_cavalry-white-teamcross-v2.png"
MASK = HERE / "light_cavalry-white-teamcross-v2-mask.png"
REVIEW = HERE / "light_cavalry-white-teamcross-v2-review.png"
MANIFEST = HERE / "light_cavalry-white-teamcross-v2.json"


def polygon_mask(size: tuple[int, int], points: list[tuple[int, int]]) -> np.ndarray:
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return np.asarray(mask, dtype=np.float32) / 255.0


def cross_shape(size: tuple[int, int]) -> np.ndarray:
    # Draw at 4x so the authored team mask has clean fractional edge coverage.
    scale = 4
    high = Image.new("L", (size[0] * scale, size[1] * scale))
    draw = ImageDraw.Draw(high)
    # Place the cross on a continuous front panel, left of the black central
    # opening and leather clasps. The first candidate's centered cross became
    # a low horizontal belt stripe once mapped onto the actual GR2 rider.
    for x0, y0, x1, y1 in ((162, 27, 175, 103), (143, 47, 186, 59)):
        draw.rectangle((x0 * scale, y0 * scale, x1 * scale, y1 * scale), fill=255)
    return np.asarray(high.resize(size, Image.Resampling.LANCZOS), dtype=np.float32)


def panel(image: Image.Image, caption: str, factor: int = 3) -> Image.Image:
    canvas = Image.new("RGB", (image.width * factor, image.height * factor + 28), (41, 43, 43))
    canvas.paste(image.resize((image.width * factor, image.height * factor), Image.Resampling.NEAREST), (0, 28))
    ImageDraw.Draw(canvas).text((8, 7), caption, fill="white", font=ImageFont.load_default())
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_DDS)
    args = parser.parse_args()
    if not args.source.is_file():
        raise SystemExit(f"Source DDS missing: {args.source}")
    original = Image.open(args.source).convert("RGBA")
    if original.size != (256, 256):
        raise SystemExit(f"Expected 256x256 SH2 Hobilar atlas, got {original.size}")
    src = np.asarray(original, dtype=np.uint8)
    rgb = src[:, :, :3].astype(np.float32)
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    # UV outlines of the leather coat and its detached lower skirt. The colour
    # predicate protects black undershirt, metallic buckles, exposed skin and
    # nearby packed islands within those outlines.
    upper_left = polygon_mask(original.size, [
        (130, 20), (153, 7), (172, 14), (177, 29), (180, 56),
        (184, 145), (142, 150), (128, 139), (127, 34),
    ])
    upper_right = polygon_mask(original.size, [
        (220, 9), (248, 19), (252, 34), (250, 141), (235, 150),
        (201, 147), (200, 54), (209, 23),
    ])
    lower = polygon_mask(original.size, [
        (166, 153), (237, 153), (249, 167), (254, 207), (240, 217),
        (158, 217), (149, 208), (152, 171),
    ])
    yy, xx = np.indices((256, 256))
    brown = (red > green + 4) & (green > blue + 2) & (red >= 25)
    centre_strip = (xx >= 181) & (xx <= 200) & (yy >= 35) & (yy <= 147) & brown
    hardware = ((yy >= 59) & (yy <= 69) & (xx >= 178) & (xx <= 208)) | (
        (yy >= 97) & (yy <= 107) & (xx >= 177) & (xx <= 212)
    )
    # Inside the two hand-traced coat panels, also recolor dark brown folds.
    # The earlier brown-only rule left pepper-like brown holes in the ivory.
    upper_panels = ((upper_left + upper_right) > 0) & (red >= 12)
    lower_panel = (lower > 0) & (red >= 20)
    garment = upper_panels | lower_panel | centre_strip
    garment &= ~hardware

    # Remap the source leather luminance to an ivory range. This retains
    # wrinkles, dark folds and wear; it does not paint a flat white sticker.
    luminance = red * 0.2126 + green * 0.7152 + blue * 0.0722
    ivory = np.clip(175 + (luminance - 40) * 1.05, 122, 235)
    # The 3D test showed the shoulder/chest reading blotchy gray; raise its
    # dark texture planes while retaining the original relative fold relief.
    ivory[upper_panels | centre_strip] = np.clip(
        195 + (luminance[upper_panels | centre_strip] - 40) * 0.72, 150, 238
    )
    result = src.copy()
    for channel, offset in enumerate((4, 2, -4)):
        result[:, :, channel][garment] = np.rint(
            np.clip(ivory[garment] + offset, 0, 255)
        ).astype(np.uint8)

    # The cross's colour texture is neutral, allowing the DE player palette to
    # supply red, blue or any other team colour without an unwanted red cast.
    # Keep the relief in the cross; full-red pixels in the separate mask select
    # only the cross, never the surrounding white coat.
    team = np.rint(cross_shape(original.size) * garment).astype(np.uint8)
    cross = team > 0
    raised = np.clip(209 + (luminance - 40) * 0.55, 174, 243)
    for channel in range(3):
        result[:, :, channel][cross] = np.rint(
            (result[:, :, channel][cross] * (255 - team[cross])
             + raised[cross] * team[cross]) / 255
        ).astype(np.uint8)

    assert np.array_equal(result[:, :, 3], src[:, :, 3]), "Source specular alpha changed"
    texture = Image.fromarray(result, "RGBA")
    team_mask = Image.fromarray(team, "L")
    texture.save(TEXTURE)
    team_mask.save(MASK)

    # Flat UV comparison is deliberately labelled. Only a GR2 model render
    # can confirm cross placement on the posed rider.
    f = team.astype(np.float32)[:, :, None] / 255
    red_team = np.rint(result[:, :, :3].astype(np.float32) *
                       ((1 - f) + f * np.array([0.85, 0.10, 0.10]))).astype(np.uint8)
    blue_team = np.rint(result[:, :, :3].astype(np.float32) *
                        ((1 - f) + f * np.array([0.18, 0.34, 0.90]))).astype(np.uint8)
    originals = Image.fromarray(src[:, :, :3], "RGB").crop((123, 0, 256, 224))
    neutral = texture.convert("RGB").crop((123, 0, 256, 224))
    red_preview = Image.fromarray(red_team, "RGB").crop((123, 0, 256, 224))
    blue_preview = Image.fromarray(blue_team, "RGB").crop((123, 0, 256, 224))
    mask_preview = team_mask.convert("RGB").crop((123, 0, 256, 224))
    panels = [panel(im, label) for im, label in zip(
        (originals, neutral, red_preview, blue_preview, mask_preview),
        ("Original DDS", "White coat + neutral cross", "Red team simulation",
         "Blue team simulation", "Separate team mask (R)"),
    )]
    review = Image.new("RGB", (sum(p.width for p in panels), max(p.height for p in panels)),
                       (41, 43, 43))
    x = 0
    for p in panels:
        review.paste(p, (x, 0))
        x += p.width
    review.save(REVIEW)

    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    MANIFEST.write_text(json.dumps({
        "source": str(args.source), "sourceSha256": sha(args.source),
        "sourceAlphaPreserved": bool(np.array_equal(result[:, :, 3], src[:, :, 3])),
        "texture": TEXTURE.name, "textureSha256": sha(TEXTURE),
        "teamMask": MASK.name, "teamMaskSha256": sha(MASK),
        "teamMaskMeaning": "UV-space cross selection for DE sprite mask.R; DDS alpha remains specular",
        "review": REVIEW.name, "reviewSha256": sha(REVIEW),
        "garmentPixels": int(garment.sum()), "crossPixels": int(cross.sum()),
        "notes": ["Flat UV candidate only; inspect an imported GR2 rider before approval.",
                  "Render team mask with UV sampling, not inverse diffuse alpha."],
    }, indent=2) + "\n")
    print("HOBILAR_WHITE_TEAMCROSS_CANDIDATE", TEXTURE, MASK, REVIEW)


if __name__ == "__main__":
    main()
