"""Validate raw Hobilar team-mask channels and color/mask alpha agreement."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    opt = p.parse_args()
    directory = opt.directory.resolve()
    manifest = json.loads((directory / "proof-manifest.json").read_text(encoding="utf-8"))
    rows = []
    for frame in manifest["frames"]:
        color = np.asarray(Image.open(directory / frame["color"]).convert("RGBA"), dtype=np.uint8)
        mask = np.asarray(Image.open(directory / frame["mask"]).convert("RGBA"), dtype=np.uint8)
        if color.shape != mask.shape:
            raise AssertionError(f"{frame['key']}: color/mask dimensions differ")
        if not np.array_equal(color[:, :, 3], mask[:, :, 3]):
            count = int(np.count_nonzero(color[:, :, 3] != mask[:, :, 3]))
            raise AssertionError(f"{frame['key']}: {count} color/mask alpha pixels differ")
        visible = mask[:, :, 3] > 0
        selected = (mask[:, :, 0] > 0) & visible
        if not selected.any():
            raise AssertionError(f"{frame['key']}: team mask R is empty")
        if np.any(mask[:, :, 1][visible]) or np.any(mask[:, :, 2][visible]):
            raise AssertionError(f"{frame['key']}: raw team proof should contain only R")
        if frame["teamSelectedPennantTriangles"] != 18:
            raise AssertionError(f"{frame['key']}: pennant fabric topology changed")
        rows.append({"key": frame["key"], "size": list(color.shape[:2][::-1]),
                     "selectedPixels": int(selected.sum()),
                     "visiblePixels": int(visible.sum()),
                     "alphaIdentical": True,
                     "greenBlueZero": True})
    if len(rows) != 3:
        raise AssertionError(f"Expected exactly 3 bounded proof frames, got {len(rows)}")
    report = {"status": "pass", "purpose": "raw team-mask proof only; green cutaway/shadow not built",
              "frames": rows}
    target = directory / "validation.json"
    if target.exists():
        raise FileExistsError(target)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
