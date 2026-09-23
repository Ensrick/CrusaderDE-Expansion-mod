"""Isolate the kite shield's three painted crosses for team-color rendering.

This is an offline, deterministic UV texture edit. The licensed source is read
only; non-cross RGB pixels and all other source PBR maps remain unchanged.
It deliberately does not fit the mesh, render sprites, or install anything.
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
SOURCE = ROOT / "output/shc2-men-at-arms/shield-source-v1/1K/Kite_shield_low_Kite_Shield_BaseColor.tga"
DEFAULT_OUT = ROOT / "output/shc2-men-at-arms/2d-candidates/shield-team-cross-v1"
EXPECTED_SOURCE_SHA256 = "17f53b06acbde4f0f8b00b1d0575e0de0873b94942b17b0e90464a5012364c27"
# Pixel seeds on the supplied 1K atlas: large cross, left small cross, right small cross.
SEEDS = ((205, 5), (140, 120), (295, 92))
EXPECTED_COMPONENT_PIXELS = ((25000, 26500), (400, 550), (400, 550))
TEAM_PREVIEW = {"red": (0.81, 0.16, 0.20), "blue": (0.16, 0.49, 0.79)}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def seeded_component(binary: np.ndarray, seed: tuple[int, int]) -> np.ndarray:
    """Four-connected painted island, so separate stains cannot be selected."""
    width, height = binary.shape[1], binary.shape[0]
    x, y = seed
    if not binary[y, x]:
        raise ValueError(f"Cross seed missing from source texture: {seed}")
    component = np.zeros_like(binary, dtype=np.uint8)
    component[y, x] = 1
    queue = deque([(x, y)])
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and binary[ny, nx] and not component[ny, nx]:
                component[ny, nx] = 1
                queue.append((nx, ny))
    return component.astype(bool)


def build_art(source: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
    if source.shape != (1024, 1024, 3):
        raise ValueError(f"Unexpected source texture dimensions: {source.shape}")
    channels = source.astype(np.int16)
    red, green, blue = (channels[:, :, i] for i in range(3))
    yy, xx = np.indices(red.shape)
    # The painted red has R-G about 70 and B approximately G. The unpainted
    # shield face has R-G about 5, while brown wood has B far below G.
    pigment = ((red - green > 8) & (blue - green >= -4) & (red > 70) &
               (xx < 390) & (yy < 870))
    components = [seeded_component(pigment, seed) for seed in SEEDS]
    counts = [int(component.sum()) for component in components]
    for i, (count, (minimum, maximum)) in enumerate(zip(counts, EXPECTED_COMPONENT_PIXELS)):
        if not minimum <= count <= maximum:
            raise ValueError(f"Painted cross component {i} changed: {count} pixels")
    core = np.logical_or.reduce(components)
    # Permit only a 3-pixel antialiased fringe around those three islands.
    support = np.asarray(Image.fromarray((core * 255).astype(np.uint8), "L")
                         .filter(ImageFilter.MaxFilter(7))) > 0
    chroma = red - green
    alpha = np.clip((chroma.astype(np.float32) - 5.0) / 65.0, 0.0, 1.0)
    alpha *= (support & (blue - green >= -4) & (red > 70))
    selection = np.rint(alpha * 255.0).astype(np.uint8)

    # On this source, main red is roughly (140, 70, 72), adjacent off-white
    # roughly (175, 170, 169). Undo the pigment by that measured color delta,
    # weighted by coverage; the red-channel source shading remains intact.
    correction = np.array((35.0, 100.0, 97.0), dtype=np.float32)
    neutral = np.clip(np.rint(source.astype(np.float32) + alpha[:, :, None] * correction),
                      0, 255).astype(np.uint8)
    if not np.array_equal(neutral[selection == 0], source[selection == 0]):
        raise AssertionError("Non-cross atlas pixels changed")
    if np.any(selection[xx >= 390]) or np.any(selection[yy >= 870]):
        raise AssertionError("Selection escaped the shield-face atlas area")
    stats = {"componentPixels": counts, "maskNonzeroPixels": int(np.count_nonzero(selection)),
             "fullySelectedPixels": int(np.count_nonzero(selection == 255)),
             "changedRgbPixels": int(np.count_nonzero(np.any(neutral != source, axis=2)))}
    return neutral, selection, stats


def make_preview(source: np.ndarray, neutral: np.ndarray, selection: np.ndarray,
                 color: tuple[float, float, float]) -> np.ndarray:
    mask = selection.astype(np.float32)[:, :, None] / 255.0
    tint = neutral.astype(np.float32) * np.asarray(color, dtype=np.float32)
    return np.clip(np.rint(neutral * (1.0 - mask) + tint * mask), 0, 255).astype(np.uint8)


def make_contact(paths: list[tuple[str, Path]], output: Path) -> None:
    width, height, gap, label_height = 300, 672, 20, 28
    sheet = Image.new("RGB", (len(paths) * (width + gap) + gap, height + label_height + 2 * gap),
                      (44, 44, 48))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (name, path) in enumerate(paths):
        image = Image.open(path).convert("RGB").crop((0, 0, 385, 862))
        resized = image.resize((width, height), Image.Resampling.LANCZOS)
        x = gap + index * (width + gap)
        sheet.paste(resized, (x, gap + label_height))
        draw.text((x, gap + 6), name, fill=(239, 239, 239), font=font)
    sheet.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    source_path, out = args.source.resolve(), args.out.resolve()
    if out.exists():
        parser.error(f"Refusing to overwrite immutable candidate: {out}")
    source_hash = sha256(source_path)
    if source_hash != EXPECTED_SOURCE_SHA256:
        parser.error(f"Unexpected source hash: {source_hash}")
    source = np.asarray(Image.open(source_path).convert("RGB"), dtype=np.uint8)
    neutral, selection, stats = build_art(source)
    out.mkdir(parents=True, exist_ok=False)
    files: dict[str, Path] = {}
    files["neutralBaseColor"] = out / "kite-shield-neutral-basecolor.png"
    Image.fromarray(neutral, "RGB").save(files["neutralBaseColor"])
    files["crossTeamMask"] = out / "kite-shield-cross-team-mask.png"
    Image.fromarray(selection, "L").save(files["crossTeamMask"])
    files["originalBaseColorReview"] = out / "kite-shield-original-review.png"
    Image.fromarray(source, "RGB").save(files["originalBaseColorReview"])
    for team, color in TEAM_PREVIEW.items():
        files[f"{team}Preview"] = out / f"kite-shield-{team}-preview.png"
        Image.fromarray(make_preview(source, neutral, selection, color), "RGB").save(
            files[f"{team}Preview"])
    files["contactSheet"] = out / "kite-shield-cross-contact.png"
    make_contact([(key, files[key]) for key in ("originalBaseColorReview", "neutralBaseColor",
                                                "redPreview", "bluePreview", "crossTeamMask")],
                 files["contactSheet"])
    manifest = {
        "schema": "men-at-arms-kite-shield-team-cross-v1",
        "status": "offline 2D art candidate only; not fitted, rendered, or installed",
        "sourceBaseColor": str(source_path), "sourceBaseColorSha256": source_hash,
        "modelAuthor": "bucklerowe",
        "license": "CGTrader Royalty Free License (no AI); deterministic pixel edit only",
        "selection": "Three seeded connected red-pigment components plus 3px antialias support; excludes separate stains, wood, straps, and rear face",
        "maskMeaning": "8-bit coverage of painted large cross and two small crosses; use to tint neutral base in renderer",
        "neutralization": "source RGB + selection coverage * (35,100,97), derived from source red/adjacent off-white",
        "validationNeeded": "3D UV/material preview, including edge seams, under production lighting and team palettes",
        **stats,
        "files": {key: {"path": str(path), "sha256": sha256(path)} for key, path in files.items()},
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(manifest_path), **stats}, indent=2))


if __name__ == "__main__":
    main()
