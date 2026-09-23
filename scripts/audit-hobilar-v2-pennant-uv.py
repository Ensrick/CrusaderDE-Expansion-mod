"""Measure how much of a candidate team cross lies on the donor flag UV island."""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
probe = json.loads((ROOT / "output/sh2-hobilar/v2-geometry-uv-probe-20260923.json").read_text())
size = 1024
domain = Image.new("L", (size, size))
pen = ImageDraw.Draw(domain)
for face in probe["flag"]["facesUv"][:9]:
    pen.polygon([(round(u * size), round((1 - v) * size)) for u, v in face["uv"]], fill=255)
inside = np.asarray(domain) > 0
y, x = np.indices((size, size))
u = x / size
v = 1 - y / size
for center_v in (0.76, 0.78, 0.80, 0.82, 0.84, 0.85, 0.86, 0.88, 0.90, 0.92):
    vertical = (abs(u - .3326) < .0085) & (abs(v - center_v) < .053)
    horizontal = (abs(u - .3326) < .038) & (abs(v - center_v) < .0125)
    cross = vertical | horizontal
    hit = cross & inside
    print(json.dumps({"crossCenterV": center_v, "crossPixels": int(cross.sum()),
                      "insideFlagPixels": int(hit.sum()),
                      "overlapFraction": round(float(hit.sum() / cross.sum()), 4)}))
