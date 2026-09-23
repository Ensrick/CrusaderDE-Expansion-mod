"""Stage the native SC2 Men-at-Arms spear mesh for an offline animation proof.

Downloaded and game-owned sources remain in ignored output. This exports only a
local JSON mesh for the Blender proof; it does not modify a game installation.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2\assets\assets.v")
MEMBER = "meshes/props/weapons/spear.high.MODEL"
OUTPUT = ROOT / "output/shc2-men-at-arms/props-proof-v1"


class XorArchive(io.BufferedIOBase):
    def __init__(self, path: Path):
        self.source = path.open("rb")
        self.table = bytes(i ^ 0x55 for i in range(256))

    def read(self, size=-1):
        return self.source.read(size).translate(self.table)

    def seek(self, offset, whence=0):
        return self.source.seek(offset, whence)

    def tell(self):
        return self.source.tell()

    def seekable(self):
        return True

    def readable(self):
        return True

    def close(self):
        self.source.close()
        super().close()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    model_file = args.output / "spear.high.model"
    json_file = args.output / "spear-high-model.json"
    report_file = args.output / "spear-source.json"
    if not model_file.exists():
        with XorArchive(args.archive) as source, ZipFile(source) as zip_file:
            model_file.write_bytes(zip_file.read(MEMBER))
    if not json_file.exists():
        subprocess.run(
            [sys.executable, str(ROOT / "read_ranger_model.py"), str(model_file), str(json_file)],
            cwd=ROOT,
            check=True,
        )
    result = {
        "source": str(args.archive),
        "member": MEMBER,
        "model": {"path": str(model_file), "sha256": sha(model_file)},
        "parsed": {"path": str(json_file), "sha256": sha(json_file)},
        "status": "offline proof source; not installed or packaged",
    }
    report_file.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
