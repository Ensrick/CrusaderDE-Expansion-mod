"""Build a two-sided SH2 pennant UV mask with a team-color cross only.

The donor flag's 18 triangles form two coincident UV sides in u=.277..388,
v=.717..980. The beauty remains neutral white; only this texture contributes
to SHCDE sprite mask R. No donor texture or frozen v1 asset is edited.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "output/sh2-hobilar/v2-geometry-uv-probe-20260923.json"
SIZE = 1024
AA = 4
U0, U1 = 0.27702, 0.38817
V0, V1 = 0.71679, 0.98041
UC, VC = 0.3326, 0.7900


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixel(u: float, v: float, size: int) -> tuple[int, int]:
    return round(u * size), round((1 - v) * size)


def rectangle(draw: ImageDraw.ImageDraw, u0: float, v0: float, u1: float, v1: float,
              size: int, fill) -> None:
    x0, y1 = pixel(u0, v0, size)
    x1, y0 = pixel(u1, v1, size)
    draw.rectangle((x0, y0, x1, y1), fill=fill)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    out = opt.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    probe = json.loads(PROBE.read_text(encoding="utf-8"))
    if probe["schema"] != "hobilar-v2-geometry-uv-probe-v1" or probe["flag"]["faces"] != 18:
        raise ValueError("Expected audited 18-triangle donor flag UVs")
    uvs = [uv for face in probe["flag"]["facesUv"] for uv in face["uv"]]
    if any(not U0 - .001 <= uv[0] <= U1 + .001 or not V0 - .001 <= uv[1] <= V1 + .001
           for uv in uvs):
        raise ValueError("Donor pennant UV island changed")
    high = Image.new("L", (SIZE * AA, SIZE * AA), 0)
    draw = ImageDraw.Draw(high)
    # A white European/Templar-style cross on neutral cloth, not a full-cloth
    # team tint: long center stroke along flag length, short crossbar across.
    # The 0.65-scale hanging pennant reduces a thin cross to a few faint
    # pixels. This expanded design keeps both strokes readable at 1× without
    # filling the whole cloth panel with team color.
    vertical = (UC - .012, VC - .065, UC + .012, VC + .065)
    horizontal = (UC - .046, VC - .017, UC + .046, VC + .017)
    for shape in (vertical, horizontal):
        rectangle(draw, *shape, SIZE * AA, fill=255)
    mask_l = high.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    mask = Image.merge("RGB", (mask_l, mask_l, mask_l))
    out.mkdir(parents=True)
    mask_path = out / "pennant-cross-uvmask.png"
    mask.save(mask_path)
    # Visual UV audit: both coincident donor sides, island boundary and mask.
    crop = (round((U0 - .018) * SIZE), round((1 - V1 - .018) * SIZE),
            round((U1 + .018) * SIZE), round((1 - V0 + .018) * SIZE))
    review = Image.new("RGB", (SIZE, SIZE), (242, 241, 235))
    tint = Image.new("RGB", mask.size, (188, 28, 43))
    review.paste(tint, (0, 0), mask_l)
    pen = ImageDraw.Draw(review)
    for face in probe["flag"]["facesUv"][:9]:
        coords = [pixel(uv[0], uv[1], SIZE) for uv in face["uv"]]
        pen.line(coords + [coords[0]], fill=(28, 112, 89), width=2)
    review_path = out / "pennant-cross-uv-review.png"
    review.crop(crop).resize(((crop[2] - crop[0]) * 4, (crop[3] - crop[1]) * 4),
                             Image.Resampling.NEAREST).save(review_path)
    manifest = {
        "schema": "hobilar-v2-pennant-cross-uvmask-v1",
        "status": "candidate UV team selection; neutral white beauty, cross-only mask R; no game install",
        "sourceProbe": str(PROBE.resolve()), "sourceProbeSha256": sha256(PROBE),
        "flagFaces": 18, "uvBounds": [[U0, V0], [U1, V1]],
        "crossRectanglesUv": [list(vertical), list(horizontal)],
        "frontAndBackShareUv": True,
        "mask": {"path": str(mask_path), "sha256": sha256(mask_path)},
        "review": {"path": str(review_path), "sha256": sha256(review_path)},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(out / "manifest.json")


if __name__ == "__main__":
    main()
