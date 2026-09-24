"""Probe selected donor DDS pixel centers against parsed Knight model UVs.

This prints sparse mesh positions for the alpha-island audit in
KNIGHT_2D_TEXTURE_HANDOFF.md. It does not identify semantic body parts by
itself; inspect the textured pose before defining any team-colour mask.
"""

import json
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[1]
for model, size, points in (
    ("sc2-rider-model.json", 512, [(277, 178), (462, 385)]),
    ("sh3-rider-model.json", 256, [(240, 30)]),
):
    data = json.loads((root / model).read_text())
    uv = np.asarray(data["uv"])
    pos = np.asarray(data["positions"])
    tri = np.asarray(data["indices"]).reshape(-1, 3)
    for x, y in points:
        for flip in (False, True):
            p = np.asarray([x / size, (1 - y / size) if flip else y / size])
            results = []
            for ids in tri:
                abc = uv[ids]
                A = np.stack((abc[0] - abc[2], abc[1] - abc[2]), axis=1)
                det = np.linalg.det(A)
                if abs(det) < 1e-10:
                    continue
                b01 = np.linalg.solve(A, p - abc[2])
                bary = np.asarray([b01[0], b01[1], 1 - sum(b01)])
                if np.all(bary >= -1e-5):
                    results.append(np.round(np.sum(pos[ids] * bary[:, None], axis=0), 1).tolist())
            print(model, x, y, "flip", flip, "positions", results[:20])
