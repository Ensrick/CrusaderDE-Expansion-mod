"""Build Hobilar selected-unit art from a paired 3D portrait render.

The detail portrait is a plateless 133x220 cutout. Troop normal/hover are
100x190 complete sprites: the same figure on the recovered native stone plate.
All three have paired straight-alpha, R-only team-selection masks. The six
outputs match VariantSelectedUnitDetailPortrait/VariantSelectionBar's paths.

No Blender, game, installation, or image-generation service is used here.
See HOBILAR_SELECTED_ART_PIPELINE.md for the extraction and reproducible run.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]
SOURCE_HELPER = ROOT / "scripts/build-hobilar-barracks-icon-candidate.py"
OUTPUT_NAMES = (
    "hobilar-detail-neutral.png", "hobilar-detail-mask.png",
    "hobilar-troop-normal-neutral.png", "hobilar-troop-normal-mask.png",
    "hobilar-troop-hover-neutral.png", "hobilar-troop-hover-mask.png",
)
KNIGHT_CANVAS = (100, 190)
KNIGHT_BUTTON = (45, 86)
RED = (204, 28, 56)
BLUE = (15, 146, 212)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def load_rgba(path: Path) -> Image.Image:
    if not path.is_file():
        raise FileNotFoundError(path)
    with Image.open(path) as source:
        return source.convert("RGBA")


def verify_source_manifests(portrait_dir: Path, native_dir: Path, plate_dir: Path,
                            inputs: dict[str, Path]) -> dict:
    """Reject a stale or mismatched extraction, without pinning a game version."""
    result = {}
    manifest = portrait_dir / "manifest.json"
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf8"))
        for source, key in (("portraitNeutral", "color"), ("portraitMask", "mask")):
            expected = data.get("outputs", {}).get(key, {}).get("sha256", "").upper()
            if not expected or sha256(inputs[source]) != expected:
                raise ValueError(f"Portrait {source} differs from its render manifest")
        result["portrait"] = {"path": str(manifest), "sha256": sha256(manifest),
                              "sourceJobSha256": data.get("sourceJobSha256")}
    native_manifest = native_dir / "measurements.json"
    if not native_manifest.is_file():
        raise FileNotFoundError("Native Knight extraction needs measurements.json: " + str(native_manifest))
    data = json.loads(native_manifest.read_text(encoding="utf8"))
    for source, key in (("knightNormal", "UI-Buttons K027"),
                        ("knightHover", "UI-Buttons K028")):
        row = next((item for item in data.get("sprites", []) if item.get("key") == key), None)
        if row is None or row.get("file") != inputs[source].name or \
                row.get("sha256", "").upper() != sha256(inputs[source]):
            raise ValueError(f"Native Knight {key} differs from its atlas extraction record")
    if data.get("spriteSize") != list(KNIGHT_CANVAS) or data.get("buttonLogical") != list(KNIGHT_BUTTON):
        raise ValueError("Native Knight extraction canvas/button dimensions changed")
    result["nativeKnight"] = {"path": str(native_manifest), "sha256": sha256(native_manifest),
                              "keys": ["UI-Buttons K027", "UI-Buttons K028"]}
    plate_manifest = plate_dir / "provenance.json"
    if not plate_manifest.is_file():
        raise FileNotFoundError("Recovered native plate needs provenance.json: " + str(plate_manifest))
    data = json.loads(plate_manifest.read_text(encoding="utf8"))
    for source in ("plateNormal", "plateHover"):
        expected = data.get("outputs", {}).get(inputs[source].name, "").upper()
        if not expected or sha256(inputs[source]) != expected:
            raise ValueError(f"Native {source} differs from plate recovery record")
    result["plate"] = {"path": str(plate_manifest), "sha256": sha256(plate_manifest),
                       "method": data.get("plateFrom", {}).get("method")}
    return result


def validate_pair(neutral: Image.Image, mask: Image.Image, label: str) -> dict:
    if neutral.size != mask.size:
        raise ValueError(f"{label}: neutral and mask dimensions differ")
    n, m = np.asarray(neutral), np.asarray(mask)
    if not np.array_equal(n[:, :, 3], m[:, :, 3]):
        raise ValueError(f"{label}: neutral and mask alpha differ")
    if np.any(m[:, :, 1:3]):
        raise ValueError(f"{label}: mask G/B must be zero")
    selected = (m[:, :, 0] > 0) & (m[:, :, 3] > 0)
    if not np.any(selected):
        raise ValueError(f"{label}: no visible team selection")
    return {"size": list(neutral.size), "alphaIdentical": True, "maskROnly": True,
            "visibleTeamPixels": int(np.count_nonzero(selected))}


def knight_figure_bounds(knight: Image.Image, plate: Image.Image) -> tuple[int, int, int, int]:
    """Measure K027 versus its recovered plate; reject isolated noisy pixels."""
    k, p = np.asarray(knight).astype(np.int16), np.asarray(plate).astype(np.int16)
    diff = np.maximum(np.max(np.abs(k[:, :, :3] - p[:, :, :3]), axis=2),
                      np.abs(k[:, :, 3] - p[:, :, 3]))
    binary = Image.fromarray((diff > 26).astype(np.uint8) * 255, "L")
    binary = np.asarray(binary.filter(ImageFilter.MedianFilter(3))) > 0
    ys, xs = np.where(binary)
    if not len(xs):
        raise ValueError("K027 does not differ from the recovered plate")
    box = (int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1))
    # The current verified K027 extraction is (6, 11, 86, 147). A changed game
    # atlas or damaged plate should fail rather than silently shrink the mount.
    if not (0 <= box[0] <= 12 and 4 <= box[1] <= 20 and
            80 <= box[2] <= 95 and 140 <= box[3] <= 160):
        raise ValueError(f"Implausible native Knight figure bounds {box}")
    return box


def place_figure(figure: Image.Image, mask: Image.Image,
                 box: tuple[int, int, int, int], plate: Image.Image,
                 scale: float) -> tuple[Image.Image, Image.Image, dict]:
    """Fit the complete silhouette, share Knight's foot baseline, tint only figure."""
    crop = figure.getchannel("A").getbbox()
    if not crop:
        raise ValueError("Plateless portrait is empty")
    fig, selected = figure.crop(crop), mask.getchannel("R").crop(crop)
    left, top, right, bottom = box
    fit = min((right - left) / fig.width, (bottom - top) / fig.height) * scale
    size = (max(1, round(fig.width * fit)), max(1, round(fig.height * fit)))
    fig = fig.resize(size, Image.Resampling.LANCZOS)
    selected = selected.resize(size, Image.Resampling.LANCZOS)
    x, y = round((left + right - size[0]) / 2), bottom - size[1]
    if x < 0 or y < 0 or x + size[0] > plate.width or y + size[1] > plate.height:
        raise ValueError(f"Portrait would clip outside the native Knight sprite: {(x, y, *size)}")
    result = plate.copy()
    result.alpha_composite(fig, (x, y))
    alpha = np.asarray(result.getchannel("A"), dtype=np.float32)
    figure_alpha = np.asarray(fig.getchannel("A"), dtype=np.float32)
    mask_strength = np.asarray(selected, dtype=np.float32)
    region = (slice(y, y + size[1]), slice(x, x + size[0]))
    # Over a partly transparent figure edge, the stone plate contributes some
    # of the final color. Tint only the figure's share, never the stone beneath.
    share = figure_alpha / np.maximum(alpha[region], 1.0)
    red = np.zeros((plate.height, plate.width), dtype=np.uint8)
    red[region] = np.rint(np.clip(mask_strength * share, 0, 255)).astype(np.uint8)
    red[alpha == 0] = 0
    encoded = np.zeros((plate.height, plate.width, 4), dtype=np.uint8)
    encoded[:, :, 0] = red
    encoded[:, :, 3] = np.asarray(result.getchannel("A"), dtype=np.uint8)
    pair_mask = Image.fromarray(encoded, "RGBA")
    return result, pair_mask, {"sourceAlphaBounds": list(crop),
                               "scaledCompleteFigure": list(size), "position": [x, y],
                               "fitScale": round(fit, 6),
                               "footBaselineMatchesKnight": y + size[1] == bottom,
                               "portraitClipped": False}


def tint(neutral: Image.Image, mask: Image.Image, team: tuple[int, int, int]) -> Image.Image:
    base, selection = np.asarray(neutral).astype(np.float32), np.asarray(mask)
    strength = selection[:, :, 0].astype(np.float32)[:, :, None] / 255.0
    palette = np.asarray(team, dtype=np.float32)[None, None, :] / 255.0
    result = np.array(base, dtype=np.uint8)
    result[:, :, :3] = np.rint(base[:, :, :3] * (1 - strength + strength * palette)).clip(0, 255)
    return Image.fromarray(result, "RGBA")


def contact_sheet(native: Image.Image, normal: Image.Image, normal_mask: Image.Image,
                  hover: Image.Image, detail: Image.Image, detail_mask: Image.Image) -> Image.Image:
    """Include literal 45x86 display-size comparison and a 4x inspection row."""
    candidates = [("Native Knight K027", native),
                  ("Hobilar neutral", normal),
                  ("Hobilar red", tint(normal, normal_mask, RED)),
                  ("Hobilar blue", tint(normal, normal_mask, BLUE)),
                  ("Hobilar hover", hover)]
    width, height = 1200, 570
    sheet = Image.new("RGB", (width, height), (184, 179, 165))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 17)
        small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
    except OSError:
        font = small = ImageFont.load_default()
    draw.text((16, 8), "Native Knight versus Hobilar selected-unit art", font=font, fill=(31, 30, 25))
    draw.text((16, 42), "1x game button size: 45 x 86 logical", font=small, fill=(31, 30, 25))
    for i, (label, portrait) in enumerate(candidates):
        x = 18 + i * 192
        logical = portrait.resize(KNIGHT_BUTTON, Image.Resampling.LANCZOS)
        sheet.paste(logical, (x + 52, 75), logical)
        draw.text((x, 174), label, font=small, fill=(31, 30, 25))
        enlarged = logical.resize((180, 344), Image.Resampling.NEAREST)
        sheet.paste(enlarged, (x, 200), enlarged)
    # The detail pair is also checked by code and shown in a separate, uncropped preview.
    detail_card = tint(detail, detail_mask, RED)
    detail_view = detail_card.resize((66, 110), Image.Resampling.LANCZOS)
    sheet.paste(detail_view, (1025, 65), detail_view)
    draw.text((1014, 180), "plateless detail", font=small, fill=(31, 30, 25))
    return sheet


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portrait-dir", required=True, type=Path,
                        help="Folder with neutral-color.png, team-mask.png and render manifest.json")
    parser.add_argument("--native-dir", required=True, type=Path,
                        help="extract-native-troop-shields.py output with K027/K028 and measurements.json")
    parser.add_argument("--plate-dir", required=True, type=Path,
                        help="build-ranger-troop-shield.py output with two plate PNGs/provenance.json")
    parser.add_argument("--out-dir", required=True, type=Path,
                        help="Fresh ignored output/sh2-hobilar/selected-art-* folder")
    parser.add_argument("--scale", type=float, default=1.0,
                        help="Whole-figure scale relative to K027 full-silhouette bounds, default 1.0")
    opt = parser.parse_args()
    if not 0.75 <= opt.scale <= 1.0:
        parser.error("--scale must be 0.75..1.0, so the complete portrait cannot clip")
    out = opt.out_dir.resolve()
    permitted = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(permitted) or not out.name.startswith("selected-art-"):
        parser.error("Output must be a fresh folder under this worktree's output/sh2-hobilar/selected-art-*")
    if out.exists():
        raise FileExistsError("Art output already exists; use a fresh candidate folder: " + str(out))
    portrait_dir, native_dir, plate_dir = (path.resolve() for path in
                                           (opt.portrait_dir, opt.native_dir, opt.plate_dir))
    inputs = {
        "portraitNeutral": portrait_dir / "neutral-color.png",
        "portraitMask": portrait_dir / "team-mask.png",
        "knightNormal": native_dir / "knight-normal.png",
        "knightHover": native_dir / "knight-hover.png",
        "plateNormal": plate_dir / "plate-normal.png",
        "plateHover": plate_dir / "plate-hover.png",
    }
    evidence = verify_source_manifests(portrait_dir, native_dir, plate_dir, inputs)
    loaded = {key: load_rgba(path) for key, path in inputs.items()}
    validate_pair(loaded["portraitNeutral"], loaded["portraitMask"], "3D portrait")
    for key in ("knightNormal", "knightHover", "plateNormal", "plateHover"):
        if loaded[key].size != KNIGHT_CANVAS:
            raise ValueError(f"{key} is not a native 100x190 sprite")
    figure_box = knight_figure_bounds(loaded["knightNormal"], loaded["plateNormal"])
    # Share the Barracks portrait's tested crop/outline/mask transform. A different
    # future 3D pose can be substituted without painting any team pixels by hand.
    spec = importlib.util.spec_from_file_location("hobilar_barracks_art", SOURCE_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError("Cannot load Hobilar Barracks portrait helper")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    detail, detail_hover, detail_measure = helper.icon_pair(loaded["portraitNeutral"])
    detail_mask = helper.runtime_team_mask(loaded["portraitMask"],
                                           loaded["portraitNeutral"], detail, detail_measure)
    detail_stats = validate_pair(detail, detail_mask, "detail")
    if detail.getchannel("A").tobytes() != detail_hover.getchannel("A").tobytes():
        raise ValueError("Barracks normal/hover helper changed the portrait silhouette")
    troop_n, mask_n, placement_n = place_figure(detail, detail_mask, figure_box,
                                                loaded["plateNormal"], opt.scale)
    troop_h, mask_h, placement_h = place_figure(detail_hover, detail_mask, figure_box,
                                                loaded["plateHover"], opt.scale)
    pairs = {"normal": validate_pair(troop_n, mask_n, "troop normal"),
             "hover": validate_pair(troop_h, mask_h, "troop hover")}
    outputs = dict(zip(OUTPUT_NAMES, (detail, detail_mask, troop_n, mask_n, troop_h, mask_h)))
    out.mkdir(parents=True)
    for name, image in outputs.items():
        image.save(out / name)
    # Validate decoded PNGs, not only in-memory arrays.
    for stem in ("detail", "troop-normal", "troop-hover"):
        validate_pair(load_rgba(out / f"hobilar-{stem}-neutral.png"),
                      load_rgba(out / f"hobilar-{stem}-mask.png"), stem + " decoded")
    sheet = contact_sheet(loaded["knightNormal"], troop_n, mask_n, troop_h,
                          detail, detail_mask)
    sheet.save(out / "selected-art-contact-sheet.png")
    provenance = {
        "schema": "hobilar-selected-art-v1", "installed": False,
        "method": "actual SH2 3D portrait, Ranger warm-outline transform, native K027-measured whole silhouette, composited on recovered native plate; no AI image editing",
        "pillowVersion": pillow_version, "numpyVersion": np.__version__,
        "sourceHelper": {"path": str(SOURCE_HELPER), "sha256": sha256(SOURCE_HELPER)},
        "inputs": {key: {"path": str(path), "sha256": sha256(path)} for key, path in inputs.items()},
        "inputManifests": evidence,
        "nativeKnightFullFigureBox": list(figure_box), "nativeButtonLogical": list(KNIGHT_BUTTON),
        "detail": {"measurements": detail_measure, "validation": detail_stats},
        "troop": {"normalPlacement": placement_n, "hoverPlacement": placement_h,
                  "pairValidation": pairs,
                  "plateMaskRZero": True,
                  "maskMethod": "R from scaled donor figure, attenuated by figure alpha/final composite alpha; G/B=0; A copied from complete shield"},
        "outputs": {name: {"sha256": sha256(out / name), "size": list(image.size)}
                    for name, image in outputs.items()},
        "review": {"file": "selected-art-contact-sheet.png",
                   "sha256": sha256(out / "selected-art-contact-sheet.png"),
                   "status": "offline visual candidate; user in-game QA required"},
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"out": str(out), "figureBox": figure_box,
                      "placements": {"normal": placement_n, "hover": placement_h},
                      "teamPixels": {"detail": detail_stats["visibleTeamPixels"],
                                     "normal": pairs["normal"]["visibleTeamPixels"],
                                     "hover": pairs["hover"]["visibleTeamPixels"]}}, indent=2))


if __name__ == "__main__":
    main()
