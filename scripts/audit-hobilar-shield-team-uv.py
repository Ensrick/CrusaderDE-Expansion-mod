"""Read-only feasibility mask for neutralizing the SH2 Hobilar shield face.

Consumes the headless UV probe and donor DDS. Writes diagnostic JSON/mask/sheet
only under ignored output; production diffuse and sprite mask are untouched.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "output/sh2-hobilar/shield-uv-audit-20260922.json"
OUT = ROOT / "output/sh2-hobilar/shield-team-uv-feasibility-20260922-v2"
if OUT.exists():
    raise FileExistsError(OUT)
OUT.mkdir(parents=True)
probe = json.loads(PROBE.read_text(encoding="utf8"))
source = Image.open(probe["texture"]).convert("RGBA")
if source.size != (256, 256) or len(probe["meshes"]) != 1:
    raise ValueError("Unexpected SH2 shield atlas or mesh count")
mesh = probe["meshes"][0]
uv_coverage = Image.new("L", source.size)
draw = ImageDraw.Draw(uv_coverage)
for face in mesh["faces"]:
    points = [(u * 256, (1 - v) * 256) for u, v in face["uv"]]
    draw.polygon(points, fill=255)
coverage = np.asarray(uv_coverage) > 0
rgb = np.asarray(source)[:, :, :3].astype(np.int16)
yy, xx = np.indices((256, 256))
radius = np.hypot(xx - 82, yy - 124)
red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
# Select the whole painted face, including light texture flecks. The inner
# boss and outer rim are chroma-gated where their UV regions meet the paint.
maroon = (red - green >= 16) & (blue - green >= 5) & (red >= 35)
paint = coverage & (((radius >= 12) & (radius <= 40)) |
                    ((radius >= 7) & (radius < 12) & maroon) |
                    ((radius > 40) & (radius <= 44) & maroon))
mask = np.where(paint, 255, 0).astype(np.uint8)
Image.fromarray(mask, "L").save(OUT / "shield-face-mask-diagnostic.png")

base = np.asarray(source.convert("RGB"), dtype=np.uint8)
overlay = base.copy()
overlay[paint] = np.rint(base[paint] * 0.40 +
                         np.array([0, 245, 255]) * 0.60).astype(np.uint8)
marked = Image.fromarray(overlay, "RGB")
crop = (24, 62, 140, 185)
sheet = Image.new("RGB", (696, 246), (110, 110, 110))
for i, panel in enumerate((source.convert("RGB"), marked,
                           Image.fromarray(np.stack([mask] * 3, axis=2), "RGB"))):
    sheet.paste(panel.crop(crop).resize((232, 246), Image.Resampling.NEAREST),
                (i * 232, 0))
sheet.save(OUT / "shield-uv-mask-feasibility.png")

ys, xs = np.where(paint)
report = {
    "source": probe["texture"], "probe": str(PROBE),
    "meshCount": 1, "shieldVertices": mesh["vertexCount"],
    "shieldFaces": mesh["faceCount"],
    "materialFaceCounts": {str(index): sum(f["materialIndex"] == index for f in mesh["faces"])
                           for index in range(len(mesh["materials"]))},
    "shieldUvBoundsPixels": [35, 77, 129, 171],
    "uvCoveredPixels": int(coverage.sum()),
    "selectedPaintPixels": int(paint.sum()),
    "selectedPaintBoundsInclusive": [int(xs.min()), int(ys.min()),
                                         int(xs.max()), int(ys.max())],
    "method": "shield-only UV mask from maroon chroma and inner-disk radius; metal rim/boss left unselected",
    "status": "diagnostic only; no production texture or sprite mask modified",
}
(OUT / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(json.dumps(report, indent=2))
