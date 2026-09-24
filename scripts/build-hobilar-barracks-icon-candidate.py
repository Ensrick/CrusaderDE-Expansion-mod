"""Build offline Hobilar Barracks portrait candidates from actual SH2 renders.

This does not edit tracked UI assets or start Blender/the game. The pinned red
team-color proof frames include the approved front-only tabard cross and the
candidate team-colored pennant and shield. Both complete silhouettes are kept;
the flank's long, horizontal spear deliberately reveals the narrow-card tradeoff.

For a later stationary-attack GUI pose, use its raw neutral color/mask pair
(which excludes the world-sprite ground shadow):

    py -3.13 scripts/build-hobilar-barracks-icon-candidate.py --source <raw-color.png> --mask <raw-mask.png> --out-dir output/sh2-hobilar/gui-icon-candidate-<fresh-name> --label attack-quarter

Pass --runtime-art to also emit the six neutral/mask PNGs required by the
Noesis team-palette route. This is an art candidate; visual QA remains required.

The mask option makes an approximate static red-team preview from neutral RGB;
omit it when the source is already a rendered red-team beauty. A source with a
horizontal lance may still be too wide to read in one 34px Barracks niche.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "output/sh2-hobilar/gui-icon-candidate-20260923"
SOURCE_DIR = ROOT / "output/sh2-hobilar/shield-team-render-proof-20260922-v2"
SOURCES = {
    "front": (
        SOURCE_DIR / "lc_idle_1_d00_f010-red-candidate.png",
        "3766FA570B36BA1E5BB334D736819A3B6D7FA58F461904E6F8AF532E0D856F51",
    ),
    "flank": (
        SOURCE_DIR / "lc_idle_1_d02_f010-red-candidate.png",
        "61EA35719C226D2B9C672D39B155E4E58954438576EF46577D8CDDD7C280BE68",
    ),
}
REFERENCES = {
    "knight": ROOT / "output/ui-capacity-review/assets/knight.png",
    "ranger": ROOT / "ui-research/Assets/ranger-barracks-fullbody.png",
}
EXPECTED_REFERENCE_SHA = {
    "knight": "0A5742F2575233EDEAEEEA113A880E523B9C460E77BD454DB08A0AF579946B1D",
    "ranger": "117103C6F103CAE8362AEE9C88DD142460BC8FA30B335BB615BA2C6C184392AE",
}
SIZE = (133, 220)  # Default: same canvas as DE Knight; 34/133 logical-pixel scale.
PAD = 3
NATIVE_SCALE = 34 / 133
RED_PALETTE = (0.800, 0.109, 0.219)  # preview-hobilar.py's SH2 red-team material


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def pinned_image(path: Path, expected_sha: str) -> Image.Image:
    actual = sha256(path)
    if actual != expected_sha:
        raise ValueError(f"Pinned source changed: {path} {actual} != {expected_sha}")
    return Image.open(path).convert("RGBA")


def simulate_red_team(neutral: Image.Image, paired_mask: Image.Image) -> tuple[Image.Image, dict]:
    """Preview DE's red selection while retaining donor render light and texture.

    The finished mask's R is multiplied by source alpha in the sprite finisher,
    so unassociate R/A before applying the tint to straight-alpha RGB. This is
    only an icon-art approximation of runtime shader color, not a captured game
    screenshot or a replacement for the actual color/mask sprite pair.
    """
    if neutral.size != paired_mask.size:
        raise ValueError("Color and team mask dimensions differ")
    color = np.asarray(neutral.convert("RGBA"), dtype=np.uint8)
    mask = np.asarray(paired_mask.convert("RGBA"), dtype=np.uint8)
    if not np.array_equal(color[:, :, 3], mask[:, :, 3]):
        raise ValueError("Color and team mask alpha differ")
    if np.any(mask[:, :, 2]):
        raise ValueError("Team mask B must be zero")
    alpha = mask[:, :, 3].astype(np.float32)
    selection = np.clip(mask[:, :, 0].astype(np.float32) / np.maximum(alpha, 1), 0, 1)
    if not np.any(selection > 0.5):
        raise ValueError("Paired mask has no visible team-selected pixels")
    original = color[:, :, :3].astype(np.float32)
    tint = np.asarray(RED_PALETTE, dtype=np.float32)
    recolored = np.clip(np.rint(original * (1 - selection[:, :, None] +
                                          selection[:, :, None] * tint)), 0, 255).astype(np.uint8)
    result = Image.fromarray(np.dstack((recolored, color[:, :, 3])), "RGBA")
    assert result.getchannel("A").tobytes() == neutral.getchannel("A").tobytes()
    return result, {"redPaletteLinearMaterialApproximation": list(RED_PALETTE),
                    "selectedPixels": int(np.count_nonzero(selection > 0.5)),
                    "alphaIdentical": True,
                    "method": "multiply neutral beauty RGB by the SH2 red palette, blended by unassociated mask R/A"}


def icon_pair(source: Image.Image, gamma: float = 1.0,
              unsharp_percent: int = 0,
              body_pad: int = PAD,
              canvas_size: tuple[int, int] = SIZE) -> tuple[Image.Image, Image.Image, dict]:
    original_bounds = source.getchannel("A").getbbox()
    if not original_bounds:
        raise ValueError("Source has no opaque pixels")
    body = source.crop(original_bounds)
    scale = min((canvas_size[0] - 2 * body_pad) / body.width,
                (canvas_size[1] - 2 * body_pad) / body.height)
    target_size = (round(body.width * scale), round(body.height * scale))
    body = body.resize(target_size, Image.Resampling.LANCZOS)
    if gamma != 1.0 or unsharp_percent:
        rgb = body.convert("RGB")
        if gamma != 1.0:
            rgb = rgb.point(lambda value: round(255 * (value / 255) ** gamma))
        if unsharp_percent:
            crisp = rgb.filter(ImageFilter.UnsharpMask(radius=0.75, percent=unsharp_percent,
                                                       threshold=2))
            solid_mix = body.getchannel("A").point(
                lambda value: round(255 * 0.7 * max(0, min(1, (value / 255 - 0.7) / 0.3))))
            rgb = Image.composite(crisp, rgb, solid_mix)
        body = Image.merge("RGBA", (*rgb.split(), body.getchannel("A")))
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    position = ((canvas_size[0] - body.width) // 2,
                canvas_size[1] - body_pad - body.height)
    canvas.alpha_composite(body, position)

    # The Ranger's established 1.33 px warm-dark outline, at Knight source size.
    alpha = canvas.getchannel("A")
    aa = 3
    expanded = (
        alpha.resize((canvas_size[0] * aa, canvas_size[1] * aa), Image.Resampling.BICUBIC)
        .filter(ImageFilter.MaxFilter(9))
        .resize(canvas_size, Image.Resampling.LANCZOS)
    )
    stroke_alpha = expanded.point(lambda value: round(value * 0.72))
    outline = Image.new("RGBA", canvas_size, (30, 27, 19, 0))
    outline.putalpha(stroke_alpha)
    normal = Image.alpha_composite(outline, canvas)

    # Match Ranger/native Sprite2-style hover: color brightens, silhouette stays put.
    rgb = [channel.point(lambda value: min(255, round(value * 1.19)))
           for channel in canvas.split()[:3]]
    hover_body = Image.merge("RGBA", (*rgb, alpha))
    hover = Image.alpha_composite(outline, hover_body)
    assert normal.getchannel("A").tobytes() == hover.getchannel("A").tobytes()
    assert all(n >= b for n, b in zip(normal.getchannel("A").tobytes(), alpha.tobytes()))
    assert normal.getchannel("A").getbbox() == hover.getchannel("A").getbbox()
    assert body.width <= canvas_size[0] - 2 * body_pad and body.height <= canvas_size[1] - 2 * body_pad
    return normal, hover, {
        "sourceCanvasSize": list(canvas_size),
        "sourceAlphaBounds": list(original_bounds),
        "wholeSilhouetteResize": list(target_size),
        "bodyPosition": list(position),
        "finalAlphaBounds": list(normal.getchannel("A").getbbox()),
        "logicalBodySizeAtKnightScale": [round(body.width * NATIVE_SCALE, 2),
                                         round(body.height * NATIVE_SCALE, 2)],
        "sourceAspect": round((original_bounds[2] - original_bounds[0]) /
                              (original_bounds[3] - original_bounds[1]), 4),
        "iconOnlyToneGamma": gamma,
        "iconOnlyUnsharpPercent": unsharp_percent,
        "portraitBodyPaddingPixels": body_pad,
        "noCroppingExceptTransparentPadding": True,
    }


def runtime_team_mask(source_mask: Image.Image, source_color: Image.Image,
                      normal: Image.Image, measure: dict) -> Image.Image:
    """Apply exactly the icon's crop/scale/position to the R selection channel.

    Raw Blender masks are straight-alpha: R remains 255 at antialiased edge
    pixels, so no alpha unassociation is needed. The warm-dark outline and the
    transparent canvas have no team selection. The output alpha is copied from
    the fully composited neutral icon, including its outline, byte for byte.
    """
    color = np.asarray(source_color.convert("RGBA"), dtype=np.uint8)
    mask = np.asarray(source_mask.convert("RGBA"), dtype=np.uint8)
    if color.shape != mask.shape or not np.array_equal(color[:, :, 3], mask[:, :, 3]):
        raise ValueError("Portrait neutral/team-mask dimensions or alpha differ")
    if np.any(mask[:, :, 2]):
        raise ValueError("Portrait team mask B must be zero")
    if not np.any((mask[:, :, 0] > 0) & (color[:, :, 3] > 0)):
        raise ValueError("Portrait has no visible team-selected pixels")
    box = tuple(measure["sourceAlphaBounds"])
    size = tuple(measure["wholeSilhouetteResize"])
    pos = tuple(measure["bodyPosition"])
    selection = Image.fromarray(mask[:, :, 0], "L").crop(box).resize(size, Image.Resampling.LANCZOS)
    placed = Image.new("L", normal.size, 0)
    placed.paste(selection, pos)
    selected = np.array(placed, dtype=np.uint8)
    # Filtering can spread mask colour into fully transparent source padding.
    # Keep its R only where the scaled donor figure actually has coverage.
    body_alpha = Image.fromarray(color[:, :, 3], "L").crop(box).resize(size, Image.Resampling.LANCZOS)
    coverage = Image.new("L", normal.size, 0)
    coverage.paste(body_alpha, pos)
    selected[np.asarray(coverage) == 0] = 0
    neutral_alpha = np.asarray(normal.getchannel("A"), dtype=np.uint8)
    selected[neutral_alpha == 0] = 0
    output = np.zeros((normal.height, normal.width, 4), dtype=np.uint8)
    output[:, :, 0] = selected
    output[:, :, 3] = neutral_alpha
    return Image.fromarray(output, "RGBA")


def emit_runtime_pairs(out: Path, source: Image.Image, source_mask: Image.Image,
                       normal: Image.Image, hover: Image.Image, measure: dict) -> dict[str, Path]:
    team_mask = runtime_team_mask(source_mask, source, normal, measure)
    # The editor's 48x38 viewport uses Stretch.Uniform. Tall Barracks art may
    # read smaller there, so keep this paired output for QA, not auto-install.
    outputs = {
        "barracksNeutral": out / "hobilar-barracks-neutral.png",
        "barracksMask": out / "hobilar-barracks-mask.png",
        "barracksHoverNeutral": out / "hobilar-barracks-hover-neutral.png",
        "barracksHoverMask": out / "hobilar-barracks-hover-mask.png",
        "editorNeutral": out / "hobilar-editor-neutral.png",
        "editorMask": out / "hobilar-editor-mask.png",
    }
    for key, image in (("barracksNeutral", normal), ("barracksMask", team_mask),
                       ("barracksHoverNeutral", hover), ("barracksHoverMask", team_mask),
                       ("editorNeutral", normal), ("editorMask", team_mask)):
        image.save(outputs[key])
    reference = Image.open(outputs["barracksNeutral"]).getchannel("A").tobytes()
    for key, path in outputs.items():
        decoded = Image.open(path).convert("RGBA")
        if decoded.getchannel("A").tobytes() != reference:
            raise AssertionError(f"Runtime icon alpha differs: {key}")
        if key.endswith("Mask"):
            pixels = np.asarray(decoded)
            if np.any(pixels[:, :, 1:3]) or not np.any((pixels[:, :, 0] > 0) &
                                                     (pixels[:, :, 3] > 0)):
                raise AssertionError(f"Runtime icon mask is not visible R-only: {key}")
    return outputs


def checkerboard(size: tuple[int, int], cell: int = 18) -> Image.Image:
    image = Image.new("RGB", size, (184, 178, 161))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if (x // cell + y // cell) % 2:
                draw.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(215, 210, 193))
    return image


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", size)


def make_reviews(icons: dict[str, Image.Image], names: list[str], out: Path,
                 color_label: str) -> None:
    # The native sources stay at their own extracted sizes; a full-carry Hobilar
    # can use more of the real 34x82 logical portrait viewport than the Knight.
    entries = [("DE Knight", icons["knight"]), ("Ranger", icons["ranger"])] + [
        (f"Hobilar {name}", icons[name]) for name in names]
    tallest = max(icon.height for _, icon in entries)
    sheet_height = tallest + 380
    sheet = checkerboard((14 + 188 * len(entries), sheet_height), 20)
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 8), f"Barracks art | actual SH2 3D render, {color_label} | whole silhouettes",
              font=font(19), fill=(28, 27, 22))
    for i, (label, icon) in enumerate(entries):
        x = 14 + i * 188
        draw.text((x, 42), label, font=font(16), fill=(28, 27, 22))
        sheet.paste(icon, (x + (150 - icon.width) // 2, 70), icon)
        draw.text((x, 80 + tallest), f"source {icon.width}x{icon.height}",
                  font=font(13), fill=(28, 27, 22))
        # The exact 34x82 native card viewport; source dimensions use shared scale.
        box = (round(icon.width * NATIVE_SCALE), round(icon.height * NATIVE_SCALE))
        if label == "Ranger":
            box = (26, 48)  # Existing runtime uses 25.8x47.9, with 3.6px foot lift.
        fitted = icon.resize(box, Image.Resampling.LANCZOS)
        display = fitted.resize((box[0] * 3, box[1] * 3), Image.Resampling.LANCZOS)
        sheet.paste(display, (x + (150 - display.width) // 2,
                              sheet_height - 25 - display.height), display)
        draw.text((x, 103 + tallest), f"logical {box[0]}x{box[1]}",
                  font=font(13), fill=(28, 27, 22))
    sheet.save(out / "icon-contact-sheet.png")

    one = Image.new("RGB", (10 + 125 * len(entries), 128), (157, 153, 130))
    d = ImageDraw.Draw(one)
    d.text((10, 5), "1x logical Barracks card view (all complete silhouettes)", font=font(14), fill=(27, 25, 19))
    for i, (label, icon) in enumerate(entries):
        left = 12 + i * 125
        d.rectangle((left, 29, left + 34, 111), fill=(84, 89, 70), outline=(53, 54, 43))
        box = (round(icon.width * NATIVE_SCALE), round(icon.height * NATIVE_SCALE))
        if label == "Ranger":
            box = (26, 48)
        fitted = icon.resize(box, Image.Resampling.LANCZOS)
        bottom = 108 - (4 if label == "Ranger" else 0)
        one.paste(fitted, (left + (34 - fitted.width) // 2, bottom - fitted.height), fitted)
        d.text((left + 38, 58), label.replace("Hobilar ", "H "), font=font(11), fill=(27, 25, 19))
    one.save(out / "icon-actual-1x.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        help="A later actual SH2 frame, ideally raw/color/<stationary attack d07 key>.png")
    parser.add_argument("--mask", type=Path,
                        help="Paired raw/mask or finished/mask PNG when --source is neutral; simulate red team")
    parser.add_argument("--out-dir", type=Path,
                        help="Fresh ignored output/sh2-hobilar/gui-icon-candidate-* directory")
    parser.add_argument("--label", default="quarter", help="Short source label for a custom candidate")
    parser.add_argument("--tone-gamma", type=float, default=1.0,
                        help="Icon-only midtone lift, 1.0 leaves render unchanged; 0.82 is an offline A/B")
    parser.add_argument("--unsharp-percent", type=int, default=0,
                        help="Icon-only opaque-detail sharpening; 0 leaves render unchanged")
    parser.add_argument("--body-pad", type=int, default=PAD,
                        help="Transparent margin around the complete portrait (3..12 px)")
    parser.add_argument("--canvas-height", type=int, default=SIZE[1],
                        help="Source art height 220..320; taller art can fill more of the 34x82 card")
    parser.add_argument("--runtime-art", action="store_true",
                        help="Also emit six neutral/mask Barracks/editor pairs for runtime team tint")
    opt = parser.parse_args()
    if (not 0.65 <= opt.tone_gamma <= 1.1 or
            not 0 <= opt.unsharp_percent <= 100 or not 3 <= opt.body_pad <= 12 or
            not SIZE[1] <= opt.canvas_height <= 320):
        parser.error("--tone-gamma 0.65..1.1, --unsharp-percent 0..100, "
                     "--body-pad 3..12, --canvas-height 220..320")
    if opt.mask is not None and opt.source is None:
        parser.error("--mask requires --source")
    if opt.source is not None and opt.out_dir is None:
        parser.error("--source requires a fresh --out-dir")
    if opt.runtime_art and (opt.source is None or opt.mask is None):
        parser.error("--runtime-art requires --source and --mask")
    out = opt.out_dir.resolve() if opt.out_dir else DEFAULT_OUT
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or not out.name.startswith("gui-icon-candidate-"):
        parser.error("Output must be a fresh output/sh2-hobilar/gui-icon-candidate-* folder")
    if out.exists():
        raise FileExistsError(f"Review candidate already exists; use a fresh directory: {out}")
    canvas_size = (SIZE[0], opt.canvas_height)
    refs = {key: pinned_image(path, EXPECTED_REFERENCE_SHA[key])
            for key, path in REFERENCES.items()}
    prepared = {}
    measurements = {}
    sources = {}
    team_preview = None
    runtime_input = None
    if opt.source is not None:
        label = opt.label.strip().lower().replace(" ", "-")
        if not label or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in label):
            parser.error("--label must contain lowercase letters, digits, or hyphens")
        path = opt.source.resolve()
        source = Image.open(path).convert("RGBA")
        neutral_source = source.copy()
        sources[label] = {"path": str(path), "sha256": sha256(path)}
        if opt.mask is not None:
            mask_path = opt.mask.resolve()
            source_mask = Image.open(mask_path).convert("RGBA")
            source, team_preview = simulate_red_team(source, source_mask)
            sources[label]["pairedMask"] = {"path": str(mask_path), "sha256": sha256(mask_path)}
        normal, hover, measurements[label] = icon_pair(source, opt.tone_gamma,
                                                       opt.unsharp_percent, opt.body_pad,
                                                       canvas_size)
        prepared[label] = (normal, hover)
        if opt.runtime_art:
            runtime_normal, runtime_hover, runtime_measure = icon_pair(
                neutral_source, opt.tone_gamma, opt.unsharp_percent, opt.body_pad,
                canvas_size)
            runtime_input = (neutral_source, source_mask, runtime_normal,
                             runtime_hover, runtime_measure)
    else:
        for name, (path, digest) in SOURCES.items():
            source = pinned_image(path, digest)
            if source.size != (512, 512):
                raise ValueError(f"Unexpected {name} render dimensions: {source.size}")
            normal, hover, measurements[name] = icon_pair(source, opt.tone_gamma,
                                                          opt.unsharp_percent, opt.body_pad,
                                                          canvas_size)
            prepared[name] = (normal, hover)
            sources[name] = {"path": str(path), "sha256": sha256(path)}
    out.mkdir(parents=True)
    output_paths = {}
    for name, (normal, hover) in prepared.items():
        for suffix, icon in (("normal", normal), ("hover", hover)):
            path = out / f"hobilar-{name}-{suffix}.png"
            icon.save(path)
            output_paths[f"{name}{suffix.title()}"] = path
        # Pixel-level pair gate after encode/decode, not only in memory.
        a = Image.open(output_paths[f"{name}Normal"]).getchannel("A").tobytes()
        b = Image.open(output_paths[f"{name}Hover"]).getchannel("A").tobytes()
        assert a == b, f"Hover silhouette differs for {name}"
    runtime_paths = {}
    if runtime_input is not None:
        runtime_paths = emit_runtime_pairs(out, *runtime_input)
        output_paths.update(runtime_paths)
    make_reviews({"knight": refs["knight"], "ranger": refs["ranger"],
                  **{name: pair[0] for name, pair in prepared.items()}},
                 list(prepared), out,
                 "red-team simulation" if team_preview else
                 ("source colors" if opt.source else "red team"))
    output_paths.update({"contactSheet": out / "icon-contact-sheet.png",
                         "actual1x": out / "icon-actual-1x.png"})
    provenance = {
        "process": "Pillow alpha-only crop, proportional fit, warm-dark outline, fixed-alpha hover; no AI/image generation",
        "pillowVersion": pillow_version,
        "sourceReferences": {name: {"path": str(path), "sha256": sha256(path)}
                             for name, path in REFERENCES.items()},
        "donorSources": sources,
        "teamRedSimulation": team_preview,
        "iconOnlyTone": {"gamma": opt.tone_gamma, "unsharpPercent": opt.unsharp_percent},
        "portraitBodyPaddingPixels": opt.body_pad,
        "portraitCanvasSize": list(canvas_size),
        "measurements": measurements,
        "nativeKnightLogicalScale": NATIVE_SCALE,
        "outline": "Ranger method: 3x alpha MaxFilter(9), 72% RGB 30/27/19 behind render",
        "hover": "1.19x body RGB under same outline; exact normal alpha",
        "outputs": {name: {"path": str(path), "sha256": sha256(path)}
                    for name, path in output_paths.items()},
        "installed": False,
        "runtimeTeamPairs": bool(runtime_paths),
        "runtimeTeamPairContract": "six neutral/R-only mask PNGs, identical alpha including outline; editor uses same complete silhouette",
        "limitation": (f"At true 34×{round(opt.canvas_height * NATIVE_SCALE)} icon size, "
                       "very small parts such as a pennant cross may collapse to a few pixels. "
                       "Inspect the 1× sheet; keep the complete spear, shield and horse inside "
                       "the source image rather than cropping them to fake fit. Tall art also "
                       "requires a matching UI portrait-height change before installation."),
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"output": str(out), "measurements": measurements,
                      "sha256": {name: sha256(path) for name, path in output_paths.items()}}, indent=2))


if __name__ == "__main__":
    main()
