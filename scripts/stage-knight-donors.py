"""Stage exact Knight render inputs locally, outside git, from installed games.

Requires manifest from inventory-knight-donors.py. Existing mismatched files are
refused rather than replaced. No game, Blender, or audio player is launched.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "output/knight-donor-audit/manifest.json"
DEST = ROOT / "output/knight-donor-audit/local-source"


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


@contextmanager
def open_archive(path: Path):
    if path.suffix.lower() == ".v":
        with XorArchive(path) as stream, zipfile.ZipFile(stream) as archive:
            yield archive
    else:
        with zipfile.ZipFile(path) as archive:
            yield archive


def stage(game: str, record: dict, archive: zipfile.ZipFile):
    name = record["path"]
    parts = Path(name).parts
    if Path(name).is_absolute() or any(part == ".." for part in parts):
        raise ValueError(f"Unsafe archive member: {name}")
    candidates = {entry.lower(): entry for entry in archive.namelist()}
    actual = candidates.get(name.lower())
    if actual is None:
        raise FileNotFoundError(name)
    data = archive.read(actual)
    digest = hashlib.sha256(data).hexdigest()
    if digest != record["sha256"]:
        raise ValueError(f"Installed donor changed: {game}:{name}")
    path = DEST / game / actual
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing staged file differs; refusing overwrite: {path}")
        return False
    path.write_bytes(data)
    return True


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    total = 0
    written = 0
    for game, item in manifest["games"].items():
        records = (item["modelFiles"] + item["materialFiles"] + item["textures"] +
                   [bank["asset"] for bank in item["animationBanks"].values()])
        if "knightLua" in item:
            records.append(item["knightLua"])
        by_container: dict[str, list[dict]] = {}
        for record in records:
            by_container.setdefault(record["container"], []).append(record)
        for name, assets in by_container.items():
            with open_archive(Path(name)) as archive:
                for record in assets:
                    total += 1
                    written += stage(game, record, archive)
        print(f"{game}: {len(records)} checked render inputs")
    print(f"{written} new files, {total} checked; {DEST}")


if __name__ == "__main__":
    main()
