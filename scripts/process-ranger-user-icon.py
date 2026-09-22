"""Extract the user's edited Ranger portrait and prepare review-only Barracks art.

No installed game asset is written. The source is a 3:4 RGB PNG with a nearly
black baked background. A connected-component matte preserves the very thin
bow and sword while rejecting isolated background noise.
"""

from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path(
    r"%USERPROFILE%\Downloads\make_the_lighting_neutral_and_white_and_then_thats_good_bxcp6m9wd2dl6pqctj7c.png"
)
OUT = ROOT / "output/ranger-user-icon"
THRESHOLD = 8
MATTE_SIGMA = 0.65


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bbox_of(mask: np.ndarray) -> list[int]:
    ys, xs = np.nonzero(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def connected_region(mask: np.ndarray, start_xy: tuple[int, int], diagonal: bool) -> np.ndarray:
    """Flood one binary region without SciPy/OpenCV, using a padded byte mask."""
    height, width = mask.shape
    stride = width + 2
    pixels = bytearray(np.pad(mask.astype(np.uint8), 1).tobytes())
    visited = bytearray(len(pixels))
    start = (start_xy[1] + 1) * stride + start_xy[0] + 1
    assert pixels[start], f"Flood seed {start_xy} is outside its region"
    visited[start] = 1
    queue = deque([start])
    steps = (-stride, -1, 1, stride)
    if diagonal:
        steps += (-stride - 1, -stride + 1, stride - 1, stride + 1)
    while queue:
        current = queue.popleft()
        for delta in steps:
            adjacent = current + delta
            if pixels[adjacent] and not visited[adjacent]:
                visited[adjacent] = 1
                queue.append(adjacent)
    return np.frombuffer(visited, dtype=np.uint8).reshape(height + 2, width + 2)[1:-1, 1:-1].astype(bool)


def restore_enclosed_details(mask: np.ndarray, limit: int = 8) -> tuple[np.ndarray, int, int]:
    """Fill tiny holes and one source-confirmed dark cloth patch behind the hem."""
    height, width = mask.shape
    # The padded exterior is traversed once, so holes inside bow/body gaps
    # remain distinguishable from the open image background.
    outside = np.pad(~mask, 1, constant_values=True)
    exterior = connected_region(outside, (0, 0), diagonal=False)[1:-1, 1:-1]
    holes = ~mask & ~exterior
    filled = np.zeros(mask.shape, dtype=bool)
    examined = np.zeros(mask.shape, dtype=bool)
    restored_cloth = 0
    for y, x in zip(*np.nonzero(holes)):
        if examined[y, x]:
            continue
        piece = connected_region(holes, (int(x), int(y)), diagonal=True)
        examined |= piece
        size = int(piece.sum())
        bounds = bbox_of(piece)
        # Brightness-boosted inspection of the source shows a textured dark
        # trouser/under-tunic wedge here. It is not a hole in the garment; the
        # global near-black threshold punctured it. Restrict this restoration
        # to the one measured 1,486-pixel region, not nearby true bow gaps.
        dark_cloth = (1000 <= size <= 2000 and 380 <= bounds[0] <= 405
                      and bounds[2] <= 445 and 850 <= bounds[1]
                      and bounds[3] <= 1020)
        if size <= limit or dark_cloth:
            filled |= piece
            if dark_cloth:
                restored_cloth += size
    return filled, int(holes.sum() - filled.sum()), restored_cloth


def gaussian_kernel(sigma: float) -> np.ndarray:
    # Match the four-sigma finite support used by the original SciPy preview.
    radius = max(1, int(np.floor(4 * sigma + 0.5)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    values = np.exp(-0.5 * (x / sigma) ** 2)
    return values / values.sum()


def gaussian_blur(mask: np.ndarray, sigma: float) -> np.ndarray:
    """Separable edge blur with boundary behavior equivalent to SciPy reflect."""
    kernel = gaussian_kernel(sigma)
    radius = len(kernel) // 2
    work = np.pad(mask.astype(np.float32), ((radius, radius), (radius, radius)), mode="reflect")
    horizontal = sum(kernel[j] * work[:, j:j + mask.shape[1]]
                     for j in range(len(kernel)))
    return sum(kernel[j] * horizontal[j:j + mask.shape[0], :]
               for j in range(len(kernel)))


def remove_background(source: Image.Image) -> tuple[Image.Image, dict]:
    rgb = np.asarray(source.convert("RGB"), dtype=np.uint8)
    assert rgb.shape == (1200, 896, 3), f"Review source changed: {rgb.shape}"
    brightness = rgb.max(axis=2)
    candidates = brightness >= THRESHOLD
    # The bright central cloak is a stable seed. At this threshold the entire
    # soldier (including the long sword and narrow bow) is one 8-way region.
    figure = connected_region(candidates, (500, 600), diagonal=True)
    assert int(figure.sum()) > 230_000
    rejected = int(candidates.sum() - figure.sum())
    assert rejected < 500, "Unexpected detached foreground; inspect extraction"

    # Only close isolated dark specks within the figure. Large negative spaces
    # between the bow, quiver, arm and body must stay transparent.
    restored_details, large_hole_pixels, restored_cloth = restore_enclosed_details(figure)
    figure |= restored_details

    # Soft edge alpha approximates the original supersampled antialiasing.
    # Undo the black matte only on that edge; solid-body RGB is unchanged.
    coverage = gaussian_blur(figure, MATTE_SIGMA)
    coverage = np.clip(coverage, 0, 1)
    alpha = np.rint(coverage * 255).astype(np.uint8)
    straight_rgb = rgb.astype(np.float32)
    edge = (coverage > 0.015) & (coverage < 0.985)
    straight_rgb[edge] /= np.maximum(coverage[edge, None], 0.15)
    straight_rgb = np.clip(np.rint(straight_rgb), 0, 255).astype(np.uint8)
    rgba = np.dstack((straight_rgb, alpha))
    # 896x1200 becomes exactly 3:4 through symmetric transparent padding.
    result = Image.new("RGBA", (900, 1200), (0, 0, 0, 0))
    result.alpha_composite(Image.fromarray(rgba, "RGBA"), (2, 0))
    assert result.getpixel((0, 0))[3] == 0
    assert bbox_of(np.asarray(result.getchannel("A")) > 0)[1] <= 16
    proof = {
        "sourceSize": list(source.size),
        "sourceMode": source.mode,
        "background": "near-black opaque RGB",
        "thresholdMaxRGB": THRESHOLD,
        "figureComponentPixels": int(figure.sum() - restored_details.sum()),
        "rejectedDetachedCandidatePixels": rejected,
        "figureBinaryBounds": bbox_of(figure),
        "filledInteriorPixels": int(restored_details.sum()),
        "restoredDarkClothPixels": restored_cloth,
        "preservedLargeNegativeSpacePixels": large_hole_pixels,
        "edgeSigmaPixels": MATTE_SIGMA,
        "straightAlphaUnmatte": True,
        "outputSize": [900, 1200],
        "outputAlphaBounds": bbox_of(np.asarray(result.getchannel("A")) > 0),
    }
    return result, proof


def native_icon(transparent: Image.Image) -> tuple[Image.Image, Image.Image, dict]:
    bounds = transparent.getchannel("A").getbbox()
    assert bounds
    crop = transparent.crop(bounds)
    body_width = 106
    body_height = round(crop.height * body_width / crop.width)
    body = crop.resize((body_width, body_height), Image.Resampling.LANCZOS)

    # Bring out seams and material edges at the size the game will resample.
    # Keep both original alpha and the semi-transparent silhouette edge.
    rgb = body.convert("RGB")
    sharp = rgb.filter(ImageFilter.UnsharpMask(radius=0.75, percent=70, threshold=2))
    arr = np.asarray(rgb, dtype=np.float32)
    edge_arr = np.asarray(sharp, dtype=np.float32)
    body_alpha = np.asarray(body.getchannel("A"), dtype=np.float32) / 255
    mix = np.clip((body_alpha - 0.7) / 0.3, 0, 1) * 0.70
    detailed_rgb = np.clip(np.rint(arr + (edge_arr - arr) * mix[:, :, None]), 0, 255).astype(np.uint8)
    detailed = Image.fromarray(np.dstack((detailed_rgb, np.asarray(body.getchannel("A")))), "RGBA")

    pad = 3
    canvas = Image.new("RGBA", (detailed.width + 2 * pad, detailed.height + 2 * pad))
    canvas.alpha_composite(detailed, (pad, pad))
    alpha = canvas.getchannel("A")
    supersample = 3
    big = alpha.resize((alpha.width * supersample, alpha.height * supersample), Image.Resampling.BICUBIC)
    expanded = big.filter(ImageFilter.MaxFilter(9)).resize(alpha.size, Image.Resampling.LANCZOS)
    stroke_alpha = expanded.point(lambda value: round(value * 0.72))
    stroke = Image.new("RGBA", canvas.size, (30, 27, 19, 0))
    stroke.putalpha(stroke_alpha)
    normal = Image.alpha_composite(stroke, canvas)

    hover_rgb = Image.fromarray(
        np.minimum(np.rint(np.asarray(canvas.convert("RGB"), dtype=np.float32) * 1.19), 255).astype(np.uint8),
        "RGB",
    )
    hover_body = hover_rgb.convert("RGBA")
    hover_body.putalpha(alpha)
    hover = Image.alpha_composite(stroke, hover_body)
    assert hover.getchannel("A").tobytes() == normal.getchannel("A").tobytes()
    proof = {
        "alphaCrop": list(bounds),
        "bodyResize": [body_width, body_height],
        "detailTreatment": "0.75px / 70% / threshold 2 unsharp, blended 70% only on solid body",
        "outline": "1.33 source pixels, 72% opacity, RGB 30/27/19, behind figure",
        "transparentPadding": pad,
        "hover": "native Swordsman Sprite2-inspired 1.19x RGB; exact normal alpha",
        "outputSize": list(normal.size),
    }
    return normal, hover, proof


def checker(canvas: Image.Image, size: int = 16) -> None:
    draw = ImageDraw.Draw(canvas)
    for y in range(0, canvas.height, size):
        for x in range(0, canvas.width, size):
            draw.rectangle((x, y, x + size - 1, y + size - 1), fill=(177, 170, 151) if (x // size + y // size) % 2 else (206, 201, 187))


def make_reviews(transparent: Image.Image, normal: Image.Image, hover: Image.Image,
                 angle15: Image.Image) -> None:
    matte_review = Image.new("RGB", (900, 1200))
    checker(matte_review, 24)
    matte_review.paste(transparent, (0, 0), transparent)
    matte_review.save(OUT / "transparent-checker-review.png")
    matte_review.crop((355, 820, 465, 1035)).resize((440, 860), Image.Resampling.NEAREST).save(
        OUT / "hem-slit-checker-review.png"
    )

    archer = Image.open(ROOT / "output/ui-capacity-review/assets/archer.png").convert("RGBA")
    swordsman = Image.open(ROOT / "output/ui-capacity-review/assets/swordsman.png").convert("RGBA")
    sheet = Image.new("RGB", (1145, 490), (173, 164, 143))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
    title_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 21)
    d.text((15, 10), "Barracks portraits — logical size enlarged 5× smoothly", fill=(31, 27, 20), font=title_font)
    entries = [
        ("Archer", archer, (round(106 * 34 / 133), round(239 * 34 / 133))),
        ("Swordsman", swordsman, (round(107 * 34 / 133), round(201 * 34 / 133))),
        ("Edited Ranger", normal, (30, 53)),
        ("15° Ranger", angle15, (30, 53)),
        ("15° larger", angle15, (31, 60)),
    ]
    for index, (name, icon, box) in enumerate(entries):
        x0 = 15 + index * 225
        d.rectangle((x0, 56, x0 + 205, 418), fill=(95, 101, 78), outline=(52, 52, 37), width=2)
        d.text((x0 + 8, 65), name, fill=(243, 232, 203), font=font)
        # PIL thumbnail enforces the same Uniform stretch as the Noesis Image.
        fitted = icon.copy()
        fitted.thumbnail(box, Image.Resampling.LANCZOS)
        # The former NEAREST enlargement was a pixel audit. This preview uses
        # smooth resampling so reviewers can judge the visual at display size.
        display = fitted.resize((fitted.width * 5, fitted.height * 5), Image.Resampling.LANCZOS)
        ix = x0 + (205 - display.width) // 2
        iy = 390 - display.height
        sheet.paste(display, (ix, iy), display)
        d.text((x0 + 8, 438), f"logical box {box[0]}×{box[1]}", fill=(31, 27, 20), font=font)
    sheet.save(OUT / "native-scale-comparison.png")

    # True logical pixels, without a magnified pixel grid. The 15° alternatives
    # differ only in UI box dimensions; the authored source and stroke match.
    one = Image.new("RGB", (565, 168), (173, 164, 143))
    one_draw = ImageDraw.Draw(one)
    one_draw.text((10, 7), "Barracks portraits at actual 1× logical size", font=font, fill=(31, 27, 20))
    small_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 10)
    for index, (name, icon, box) in enumerate(entries):
        x0 = 10 + 112 * index
        one_draw.rectangle((x0, 35, x0 + 106, 146), fill=(95, 101, 78), outline=(52, 52, 37))
        fitted = icon.copy()
        fitted.thumbnail(box, Image.Resampling.LANCZOS)
        one.paste(fitted, (x0 + (106 - fitted.width) // 2, 125 - fitted.height), fitted)
        one_draw.text((x0 + 3, 128), name, font=small_font, fill=(243, 232, 203))
    one.save(OUT / "barracks-actual-1x.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args()
    source = args.source.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    image = Image.open(source)
    transparent, matte_proof = remove_background(image)
    transparent_path = OUT / "ranger-user-transparent-3x4.png"
    transparent.save(transparent_path)
    normal, hover, icon_proof = native_icon(transparent)
    normal_path = OUT / "ranger-user-barracks.png"
    hover_path = OUT / "ranger-user-barracks-hover.png"
    normal.save(normal_path)
    hover.save(hover_path)
    angle15_source = ROOT / "output/ranger-barracks-source15/ranger-front-15-red.png"
    angle15, angle15_hover, angle15_proof = native_icon(Image.open(angle15_source).convert("RGBA"))
    angle15_path = OUT / "ranger-15deg-barracks.png"
    angle15_hover_path = OUT / "ranger-15deg-barracks-hover.png"
    angle15.save(angle15_path)
    angle15_hover.save(angle15_hover_path)
    make_reviews(transparent, normal, hover, angle15)
    provenance = {
        "source": str(source),
        "sourceSHA256": sha256(source),
        "process": "deterministic matte and restrained icon-scale edge treatment; no generated art",
        "matte": matte_proof,
        "icon": icon_proof,
        "angle15Alternative": {"source": str(angle15_source), "sourceSHA256": sha256(angle15_source),
                               "icon": angle15_proof},
        "comparisonMethod": "LANCZOS to logical box, then smooth LANCZOS 5x enlargement; separate actual 1x strip. Prior NEAREST enlargement was diagnostic only.",
        "outputs": {
            name: {"path": str(path), "sha256": sha256(path)}
            for name, path in [
                ("transparent3x4", transparent_path),
                ("barracksNormal", normal_path),
                ("barracksHover", hover_path),
                ("angle15BarracksNormal", angle15_path),
                ("angle15BarracksHover", angle15_hover_path),
                ("transparentCheckerReview", OUT / "transparent-checker-review.png"),
                ("hemSlitCheckerReview", OUT / "hem-slit-checker-review.png"),
                ("nativeScaleComparison", OUT / "native-scale-comparison.png"),
                ("actual1xComparison", OUT / "barracks-actual-1x.png"),
            ]
        },
        "installed": False,
    }
    (OUT / "provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf8")
    print(json.dumps(provenance["outputs"], indent=2))


if __name__ == "__main__":
    main()
