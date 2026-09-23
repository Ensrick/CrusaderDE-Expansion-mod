"""Build bounded UNIT-05m black-tail texture candidates from installed SH2 donors.

This is an offline 2D source-art step. It reads the native horse GR2 UVs with
the local pure-Python GR2 parser; Blender and the game are never launched.
The small tail-cap face which shares the saddlecloth UV area is deliberately
excluded. The mane is not identified by this geometry-only pass.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import types
from pathlib import Path

from PIL import Image, ImageDraw, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2")
DEFAULT_OUTPUT = ROOT / "output/sh2-hobilar/2d-candidates/unit-05m-black-tail-v1"
PARSER_PACKAGE = ROOT / "output/hobilar-gr2-importer/io_scene_gr2"
HORSE_RELATIVE = Path("meshes/units/animals")
EXPECTED_SHA256 = {
    "horse_light_cavalry.GR2": "0de166837d976dbe5e0eaf7ca42dc031f8df39cde54c24a0b7bbc4dad7f3d0b1",
    "horse_light_cavalry.dds": "967bac45d3b0d847045391648eba7d19d0683a0fe6c09d3119045c3098ee32a9",
    "horse_light_cavalry_2.dds": "02e7d1108184a170f91b44fd55818cb0c28d53c94140eacf5343027927595377",
    "horse_light_cavalry_3.dds": "d0de809598a8b78a63d92f871b7df2776c79c21e800db10f5bb0c56114e421e3",
    "horse_light_cavalry_5.dds": "56be8098a591110966e11d72c74d5e106965792a3908fafeb3e0b192954cca94",
}
SAFE_TAIL_FACES = (78, 79, 80, 81, 82, 83, 85, 86)
OVERLAP_TAIL_FACE = 84
SCALE = 8


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_native_mesh(path: Path):
    # Import only the parser subpackage. Importing io_scene_gr2 normally loads
    # bpy, which is unavailable and unnecessary for this UV audit.
    package = types.ModuleType("io_scene_gr2")
    package.__path__ = [str(PARSER_PACKAGE)]
    sys.modules["io_scene_gr2"] = package
    import io_scene_gr2.gr2 as gr2

    meshes = gr2.extract_mesh_geometries(gr2.load_sections(gr2.read_gr2(path)))
    if len(meshes) != 1:
        raise ValueError(f"Expected one native horse mesh, found {len(meshes)}")
    mesh = meshes[0]
    if (mesh.name, mesh.vertex_count, len(mesh.triangles)) != ("horse_LC", 493, 405):
        raise ValueError("Unexpected native horse geometry")
    if len(mesh.materials) != 1 or mesh.materials[0].name != "defaultMat9":
        raise ValueError("Unexpected native horse material slots")
    if not mesh.materials[0].texture_file.lower().endswith("horse_light_cavalry.dds"):
        raise ValueError("Native horse material is bound to a different diffuse")
    if [(g.material_index, g.tri_first, g.tri_count) for g in mesh.triangle_groups] != [(0, 0, 405)]:
        raise ValueError("Unexpected native horse material assignment")
    return mesh


def tail_face_ids(mesh) -> tuple[int, ...]:
    def is_tail(vertex_id: int) -> bool:
        weights = mesh.vertex_weights[vertex_id]
        return any(mesh.bone_bindings[weight.bone_index].name.startswith("Bip01 Tail")
                   and weight.weight > 0.5 for weight in weights)

    return tuple(index for index, face in enumerate(mesh.triangles)
                 if any(is_tail(vertex_id) for vertex_id in face))


def face_uv_pixels(mesh, face_id: int) -> list[tuple[float, float]]:
    return [(mesh.uvs[vertex_id][0] * 256, mesh.uvs[vertex_id][1] * 256)
            for vertex_id in mesh.triangles[face_id]]


def rasterize_faces(mesh, faces: tuple[int, ...]) -> Image.Image:
    high = Image.new("L", (256 * SCALE, 256 * SCALE), 0)
    draw = ImageDraw.Draw(high)
    for face_id in faces:
        points = [(round(x * SCALE), round(y * SCALE))
                  for x, y in face_uv_pixels(mesh, face_id)]
        draw.polygon(points, fill=255)
    return high.resize((256, 256), Image.Resampling.BOX)


def load_rgba(path: Path) -> Image.Image:
    with Image.open(path) as source:
        if source.size != (256, 256):
            raise ValueError(f"Unexpected diffuse dimensions: {path}: {source.size}")
        return source.convert("RGBA")


def transfer_tail(target: Image.Image, donor: Image.Image, mask: Image.Image) -> tuple[Image.Image, dict]:
    rgb = Image.composite(donor.convert("RGB"), target.convert("RGB"), mask)
    result = Image.merge("RGBA", (*rgb.split(), target.getchannel("A")))
    changed = []
    for index, (old, new, coverage) in enumerate(zip(target.getdata(), result.getdata(), mask.getdata())):
        if old[3] != new[3]:
            raise AssertionError("Packed source alpha changed")
        if old[:3] != new[:3]:
            if coverage == 0:
                raise AssertionError("RGB changed outside the native tail-face UV mask")
            changed.append((index % 256, index // 256))
    if not changed:
        raise AssertionError("No pixels changed in the tail candidate")
    xs, ys = zip(*changed)
    return result, {"changedPixels": len(changed),
                    "changedBBoxXYXY": [min(xs), min(ys), max(xs) + 1, max(ys) + 1]}


def make_contact(images: dict[str, tuple[Image.Image, Image.Image]], output: Path) -> None:
    labels = (("current brown", "brown black tail"), ("black donor", "black donor"),
              ("grey donor", "grey black tail"), ("white donor", "white black tail"))
    sheet = Image.new("RGB", (4 * 512, 2 * 548 + 26), (48, 48, 48))
    draw = ImageDraw.Draw(sheet)
    for column, (key, pair) in enumerate(images.items()):
        for row, image in enumerate(pair):
            x, y = column * 512, row * 548
            draw.text((x + 8, y + 7), labels[column][row], fill=(245, 245, 245))
            sheet.paste(image.convert("RGB").resize((512, 512), Image.Resampling.NEAREST),
                        (x, y + 26))
    draw.text((8, 2 * 548 + 6), "RGB preview ignores packed alpha; tail-cap face 84 and mane remain unchanged.",
              fill=(245, 245, 245))
    sheet.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    opt = parser.parse_args()
    game_dir = (opt.game.resolve() / HORSE_RELATIVE)
    output = opt.output.resolve()
    if output.exists():
        parser.error(f"Refusing to overwrite an existing candidate directory: {output}")
    if not PARSER_PACKAGE.is_dir():
        parser.error(f"Missing local pure-Python GR2 parser: {PARSER_PACKAGE}")

    sources = {name: game_dir / name for name in EXPECTED_SHA256}
    for name, path in sources.items():
        if not path.is_file() or sha256(path) != EXPECTED_SHA256[name]:
            raise ValueError(f"Missing or changed installed donor: {path}")
    mesh = load_native_mesh(sources["horse_light_cavalry.GR2"])
    if tail_face_ids(mesh) != tuple(range(78, 87)):
        raise ValueError("Native tail-face classification changed")

    main_mask = rasterize_faces(mesh, SAFE_TAIL_FACES)
    cap_mask = rasterize_faces(mesh, (OVERLAP_TAIL_FACE,))
    if main_mask.getbbox() is None or cap_mask.getbbox() is None:
        raise AssertionError("Missing native tail UV coverage")
    if any(a and b for a, b in zip(main_mask.getdata(), cap_mask.getdata())):
        raise ValueError("Tail and cloth-overlap face UV masks intersect")
    # The one excluded cap face lies in the blue cloth part of the atlas.
    if not all(176 <= x <= 213 and 19 <= y <= 36
               for x, y in face_uv_pixels(mesh, OVERLAP_TAIL_FACE)):
        raise ValueError("Overlap tail face moved; semantic review required")
    if not all(23 <= x <= 61 and 110 <= y <= 255
               for face_id in SAFE_TAIL_FACES for x, y in face_uv_pixels(mesh, face_id)):
        raise ValueError("Main tail UV moved beyond its audited island")

    diffuse_names = {
        "brown": "horse_light_cavalry.dds",
        "black": "horse_light_cavalry_2.dds",
        "grey": "horse_light_cavalry_3.dds",
        "white": "horse_light_cavalry_5.dds",
    }
    originals = {coat: load_rgba(sources[name]) for coat, name in diffuse_names.items()}
    donor = originals["black"]
    candidates = {}
    scopes = {}
    for coat in ("brown", "grey", "white"):
        candidates[coat], scopes[coat] = transfer_tail(originals[coat], donor, main_mask)

    output.mkdir(parents=True, exist_ok=False)
    mask_path = output / "native-tail-safe-uv-mask.png"
    main_mask.save(mask_path)
    records = {}
    for coat, image in candidates.items():
        path = output / f"horse-{coat}-black-tail.png"
        image.save(path)
        # Verify the serialized PNG, not just the in-memory candidate.
        with Image.open(path) as stored:
            if stored.mode != "RGBA" or stored.size != (256, 256) or list(stored.getdata()) != list(image.getdata()):
                raise AssertionError(f"Saved candidate changed pixels: {path}")
        records[coat] = {"path": str(path), "sha256": sha256(path),
                         "dimensions": [256, 256], **scopes[coat]}
    contact = output / "coat-tail-contact.png"
    make_contact({"brown": (originals["brown"], candidates["brown"]),
                  "black": (donor, donor),
                  "grey": (originals["grey"], candidates["grey"]),
                  "white": (originals["white"], candidates["white"])}, contact)

    report = {
        "schema": "hobilar-unit-05m-black-tail-v1",
        "status": "partial 2D tail candidate; not a complete black-mane/tail variant or installed art",
        "sourceGeometry": {"path": str(sources["horse_light_cavalry.GR2"]),
                           "sha256": EXPECTED_SHA256["horse_light_cavalry.GR2"],
                           "mesh": mesh.name, "vertices": mesh.vertex_count,
                           "triangles": len(mesh.triangles), "materialSlot": mesh.materials[0].name},
        "sourceDiffuses": {coat: {"path": str(sources[name]), "sha256": EXPECTED_SHA256[name]}
                           for coat, name in diffuse_names.items()},
        "method": "RGB from native black variant _2 under eight native tail-face UV triangles; each target alpha unchanged",
        "safeTailFacesZeroBased": list(SAFE_TAIL_FACES),
        "excludedTailFaceZeroBased": OVERLAP_TAIL_FACE,
        "excludedReason": "UV x177..212,y20..35 overlaps blue cloth art; no 2D recolor without tack spill",
        "maneStatus": "no separate material or confirmed semantic mane face guide; no mane pixels changed",
        "uvMask": {"path": str(mask_path), "sha256": sha256(mask_path),
                   "nonzeroPixels": sum(pixel > 0 for pixel in main_mask.getdata()),
                   "rasterSupersampling": SCALE},
        "candidates": records,
        "contact": {"path": str(contact), "sha256": sha256(contact)},
        "script": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).resolve())},
        "pillowVersion": pillow_version,
    }
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"candidate": str(output), "manifest": str(manifest),
                      "status": report["status"], "changedPixels": {k: v["changedPixels"] for k, v in records.items()}},
                     indent=2))


if __name__ == "__main__":
    main()
