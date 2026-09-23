"""Build four UNIT-05m black-tail diffuse candidates, including the native tail cap.

The native tail cap (face 84) samples blue cloth in all installed donors, but
its UV triangle has no overlap with other horse faces. Remap textured black
hair from the black donor's main tail into that triangle. This remains a 2D
source-art proof: the mane needs a semantic 3D face guide and the textures
need a real-model preview before integration.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]
BASE_SCRIPT = ROOT / "scripts/build-hobilar-horse-black-tail.py"
BASE_SCRIPT_SHA256 = "60d10a45beaa8bce2f42b882d53e874247818b0a1ea45ef0426467f385ebe7da"
DEFAULT_OUTPUT = ROOT / "output/sh2-hobilar/2d-candidates/unit-05m-black-tail-v2"
TAIL_FACES = tuple(range(78, 87))
CAP_FACE = 84
UV_SCALE = 8
# Vertex order matches native face 84: centre tip, horse-right edge, horse-left
# edge. This triangle sits entirely inside the black donor's main-tail UVs.
# It deliberately spans 45 px along the hair to retain strand variation.
BLACK_HAIR_SOURCE_TRIANGLE = ((41.9, 250.5), (57.2, 205.0), (28.0, 205.0))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_base_builder():
    if not BASE_SCRIPT.is_file() or sha256(BASE_SCRIPT) != BASE_SCRIPT_SHA256:
        raise ValueError(f"Missing or changed audited v1 UV helper: {BASE_SCRIPT}")
    spec = importlib.util.spec_from_file_location("hobilar_horse_tail_v1", BASE_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {BASE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def high_res_uv_mask(mesh, faces: tuple[int, ...]) -> Image.Image:
    size = 256 * UV_SCALE
    image = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(image)
    for face_id in faces:
        points = [(round(mesh.uvs[vertex][0] * size), round(mesh.uvs[vertex][1] * size))
                  for vertex in mesh.triangles[face_id]]
        draw.polygon(points, fill=255)
    return image


def verify_uv_isolation(mesh) -> dict:
    tail_high = high_res_uv_mask(mesh, TAIL_FACES)
    other_high = high_res_uv_mask(mesh, tuple(i for i in range(len(mesh.triangles)) if i not in TAIL_FACES))
    if ImageChops.multiply(tail_high, other_high).getbbox() is not None:
        raise ValueError("Native tail UV faces overlap another horse face")
    cap_high = high_res_uv_mask(mesh, (CAP_FACE,))
    dilated_cap = cap_high.filter(ImageFilter.MaxFilter(2 * 2 * UV_SCALE + 1))
    if ImageChops.multiply(dilated_cap, other_high).getbbox() is not None:
        raise ValueError("Native tail cap is within 2 px of another horse UV face")

    source = Image.new("L", tail_high.size, 0)
    ImageDraw.Draw(source).polygon([(round(x * UV_SCALE), round(y * UV_SCALE))
                                    for x, y in BLACK_HAIR_SOURCE_TRIANGLE], fill=255)
    main_high = high_res_uv_mask(mesh, tuple(i for i in TAIL_FACES if i != CAP_FACE))
    if ImageChops.multiply(source, ImageChops.invert(main_high)).getbbox() is not None:
        raise ValueError("Black-hair source triangle extends beyond native main-tail UV faces")
    return {"allTailVsOtherOverlapPixelsAt8x": 0,
            "capDilated2pxVsOtherOverlapPixelsAt8x": 0,
            "sourceTriangleOutsideMainTailPixelsAt8x": 0}


def barycentric(point: tuple[float, float], triangle: list[tuple[float, float]]) -> tuple[float, float, float]:
    x, y = point
    (x0, y0), (x1, y1), (x2, y2) = triangle
    denominator = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(denominator) < 1e-6:
        raise ValueError("Degenerate native cap UV face")
    w0 = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / denominator
    w1 = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / denominator
    w2 = 1.0 - w0 - w1
    # Border pixels are selected if any part of their footprint touches the
    # cap. Clamp a centre just outside the polygon to its nearest edge.
    clamped = [min(1.0, max(0.0, weight)) for weight in (w0, w1, w2)]
    total = sum(clamped)
    return tuple(weight / total for weight in clamped)


def bilinear_rgb(image: Image.Image, x: float, y: float) -> tuple[int, int, int]:
    x, y = max(0.0, min(255.0, x - 0.5)), max(0.0, min(255.0, y - 0.5))
    x0, y0 = math.floor(x), math.floor(y)
    x1, y1 = min(x0 + 1, 255), min(y0 + 1, 255)
    fx, fy = x - x0, y - y0
    a, b, c, d = (image.getpixel((x0, y0)), image.getpixel((x1, y0)),
                  image.getpixel((x0, y1)), image.getpixel((x1, y1)))
    return tuple(round((1 - fx) * (1 - fy) * a[channel]
                       + fx * (1 - fy) * b[channel]
                       + (1 - fx) * fy * c[channel]
                       + fx * fy * d[channel]) for channel in range(3))


def paint_cap(mesh, target: Image.Image, black_donor: Image.Image, cap_footprint: Image.Image) -> Image.Image:
    destination_triangle = [(mesh.uvs[vertex][0] * 256, mesh.uvs[vertex][1] * 256)
                            for vertex in mesh.triangles[CAP_FACE]]
    rgb = target.convert("RGB")
    donor_rgb = black_donor.convert("RGB")
    for y in range(256):
        for x in range(256):
            if cap_footprint.getpixel((x, y)) == 0:
                continue
            weights = barycentric((x + 0.5, y + 0.5), destination_triangle)
            sx = sum(weight * coord[0] for weight, coord in zip(weights, BLACK_HAIR_SOURCE_TRIANGLE))
            sy = sum(weight * coord[1] for weight, coord in zip(weights, BLACK_HAIR_SOURCE_TRIANGLE))
            rgb.putpixel((x, y), bilinear_rgb(donor_rgb, sx, sy))
    return Image.merge("RGBA", (*rgb.split(), target.getchannel("A")))


def assert_pixel_scope(original: Image.Image, result: Image.Image, all_tail_footprint: Image.Image) -> dict:
    if original.mode != "RGBA" or result.mode != "RGBA" or original.size != (256, 256) or result.size != (256, 256):
        raise ValueError("Candidate mode or dimensions changed")
    before, after, mask = original.tobytes(), result.tobytes(), all_tail_footprint.tobytes()
    changed = []
    for index, coverage in enumerate(mask):
        offset = index * 4
        if before[offset + 3] != after[offset + 3]:
            raise AssertionError("Packed source alpha changed")
        if before[offset:offset + 3] != after[offset:offset + 3]:
            if coverage == 0:
                raise AssertionError("RGB changed outside the nine native tail-face UV footprints")
            changed.append((index % 256, index // 256))
    if not changed:
        raise AssertionError("Candidate changed no RGB pixels")
    xs, ys = zip(*changed)
    return {"changedPixels": len(changed),
            "changedBBoxXYXY": [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
            "outsideNineTailFacesChangedPixels": 0, "alphaChangedPixels": 0}


def full_contact(originals: dict[str, Image.Image], candidates: dict[str, Image.Image], out: Path) -> None:
    coats = ("brown", "black", "grey", "white")
    sheet = Image.new("RGB", (2048, 1124), (45, 45, 45))
    draw = ImageDraw.Draw(sheet)
    for column, coat in enumerate(coats):
        for row, image in enumerate((originals[coat], candidates[coat])):
            x, y = column * 512, row * 548
            draw.text((x + 8, y + 7), f"{coat}: {'native' if row == 0 else 'black tail v2'}", fill="white")
            sheet.paste(image.convert("RGB").resize((512, 512), Image.Resampling.NEAREST), (x, y + 26))
            # Outline the repaired native tail-tip face without modifying art.
            draw.polygon([(x + round(2 * px), y + 26 + round(2 * py))
                          for px, py in ((194.01, 34.95), (211.96, 20.41), (177.01, 20.41))],
                         outline=(255, 80, 80), width=2)
    draw.text((8, 1102), "Red outline: native face 84, repaired from black main-tail hair. RGB display ignores packed alpha.",
              fill="white")
    sheet.save(out)


def cap_contact(originals: dict[str, Image.Image], candidates: dict[str, Image.Image], out: Path) -> None:
    coats = ("brown", "black", "grey", "white")
    crop = (172, 16, 218, 40)
    scale = 8
    tile_w, tile_h = (crop[2] - crop[0]) * scale, (crop[3] - crop[1]) * scale
    sheet = Image.new("RGB", (4 * tile_w, 2 * (tile_h + 28) + 20), (45, 45, 45))
    draw = ImageDraw.Draw(sheet)
    for column, coat in enumerate(coats):
        for row, image in enumerate((originals[coat], candidates[coat])):
            x, y = column * tile_w, row * (tile_h + 28)
            draw.text((x + 5, y + 5), f"{coat} {'native blue tip' if row == 0 else 'hair remap'}", fill="white")
            sheet.paste(image.convert("RGB").crop(crop).resize((tile_w, tile_h), Image.Resampling.NEAREST),
                        (x, y + 28))
    draw.text((6, sheet.height - 16), "Face 84 only; all eight other tail faces retain the v1 donor transfer.", fill="white")
    sheet.save(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2"))
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    opt = parser.parse_args()
    output = opt.output.resolve()
    if output.exists():
        parser.error(f"Refusing to overwrite immutable candidate: {output}")
    base = load_base_builder()
    game_dir = opt.game.resolve() / base.HORSE_RELATIVE
    sources = {name: game_dir / name for name in base.EXPECTED_SHA256}
    for name, path in sources.items():
        if not path.is_file() or sha256(path) != base.EXPECTED_SHA256[name]:
            raise ValueError(f"Missing or changed installed donor: {path}")
    mesh = base.load_native_mesh(sources["horse_light_cavalry.GR2"])
    if base.tail_face_ids(mesh) != TAIL_FACES:
        raise ValueError("Native tail-face set changed")
    isolation = verify_uv_isolation(mesh)

    safe_mask = base.rasterize_faces(mesh, base.SAFE_TAIL_FACES)
    cap_mask = base.rasterize_faces(mesh, (CAP_FACE,))
    cap_footprint = cap_mask.point(lambda value: 255 if value > 0 else 0)
    all_tail_footprint = ImageChops.lighter(safe_mask, cap_footprint)
    if ImageChops.multiply(safe_mask, cap_footprint).getbbox() is not None:
        raise ValueError("Main tail and cap pixel footprints intersect")

    diffuse_names = {"brown": "horse_light_cavalry.dds", "black": "horse_light_cavalry_2.dds",
                     "grey": "horse_light_cavalry_3.dds", "white": "horse_light_cavalry_5.dds"}
    originals = {coat: base.load_rgba(sources[name]) for coat, name in diffuse_names.items()}
    black_donor = originals["black"]
    candidates = {}
    scopes = {}
    for coat, original in originals.items():
        main = original if coat == "black" else base.transfer_tail(original, black_donor, safe_mask)[0]
        candidate = paint_cap(mesh, main, black_donor, cap_footprint)
        scopes[coat] = assert_pixel_scope(original, candidate, all_tail_footprint)
        candidates[coat] = candidate

    output.mkdir(parents=True, exist_ok=False)
    safe_path, cap_path, all_path = (output / "native-main-tail-uv-mask.png",
                                     output / "native-tail-cap-uv-mask.png",
                                     output / "native-all-nine-tail-uv-mask.png")
    safe_mask.save(safe_path)
    cap_footprint.save(cap_path)
    all_tail_footprint.save(all_path)
    records = {}
    for coat, image in candidates.items():
        path = output / f"horse-{coat}-black-tail-v2.png"
        image.save(path)
        with Image.open(path) as stored:
            if stored.mode != "RGBA" or stored.size != (256, 256) or stored.tobytes() != image.tobytes():
                raise AssertionError(f"Saved PNG differs from verified candidate: {path}")
        records[coat] = {"path": str(path), "sha256": sha256(path), "dimensions": [256, 256], **scopes[coat]}
    full_path, cap_contact_path = output / "coat-tail-contact.png", output / "tail-tip-contact.png"
    full_contact(originals, candidates, full_path)
    cap_contact(originals, candidates, cap_contact_path)

    report = {
        "schema": "hobilar-unit-05m-black-tail-v2",
        "status": "four UV-complete black-tail 2D textures; mane unverified and not an installed/final UNIT-05m asset",
        "geometry": {"path": str(sources["horse_light_cavalry.GR2"]),
                     "sha256": base.EXPECTED_SHA256["horse_light_cavalry.GR2"],
                     "mesh": mesh.name, "vertices": mesh.vertex_count,
                     "triangles": len(mesh.triangles), "materialSlot": mesh.materials[0].name},
        "sourceDiffuses": {coat: {"path": str(sources[name]), "sha256": base.EXPECTED_SHA256[name]}
                           for coat, name in diffuse_names.items()},
        "nativeTailFacesZeroBased": list(TAIL_FACES),
        "capFaceZeroBased": CAP_FACE,
        "capDestinationTriangleXY": [[round(x, 4), round(y, 4)] for x, y in base.face_uv_pixels(mesh, CAP_FACE)],
        "capBlackHairSourceTriangleXY": [list(point) for point in BLACK_HAIR_SOURCE_TRIANGLE],
        "capMethod": "affine barycentric remap from black donor main-tail hair; bilinear RGB sampling; target alpha retained",
        "uvIsolation": isolation,
        "pixelScope": "RGB may change only where a pixel touches one of nine native tail faces; target alpha is byte-identical",
        "masks": {name: {"path": str(path), "sha256": sha256(path)} for name, path in
                  (("mainEight", safe_path), ("capFace84", cap_path), ("allNine", all_path))},
        "candidates": records,
        "previews": {name: {"path": str(path), "sha256": sha256(path)} for name, path in
                     (("fullContact", full_path), ("capDetail", cap_contact_path))},
        "limitations": ["Mane has no confirmed semantic 3D face/UV guide and is untouched.",
                        "No real-model render or game QA was run; cap edge and filtering need 3D review."],
        "scripts": {"v1UvHelper": {"path": str(BASE_SCRIPT), "sha256": BASE_SCRIPT_SHA256},
                    "v2Builder": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).resolve())}},
        "pillowVersion": pillow_version,
    }
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "manifest": str(manifest),
                      "candidateHashes": {coat: record["sha256"] for coat, record in records.items()},
                      "uvIsolation": isolation}, indent=2))


if __name__ == "__main__":
    main()
