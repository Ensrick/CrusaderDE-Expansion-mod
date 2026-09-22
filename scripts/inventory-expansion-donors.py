"""Read installed donor indexes; no game launch, extraction, or source modification."""
from __future__ import annotations

import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STEAM = Path(r"C:/Program Files (x86)/Steam/steamapps/common")
OUT = ROOT / "output/expansion-donor-audit"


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


TOKENS = [
    "conscript", "man_at_arms", "sergeant", "templar", "knight", "slave_driver",
    "whirling_dervish", "sassanid", "outlaw", "ranger", "archer", "maceman",
    "sapper", "burning_cart", "trebuchet", "lord", "light_cavalry", "spearman",
]


def archive_inventory(path: Path):
    with XorArchive(path) as stream, zipfile.ZipFile(stream) as archive:
        names = archive.namelist()
        lower = {n.lower(): n for n in names}
        selected = [n for n in names if any(t in n.lower() for t in TOKENS)
                    and n.lower().endswith((".high.model", ".model", ".anim"))
                    and n.lower().startswith("meshes/")]
        definitions = {}
        for short in ("models", "actors", "lords", "buildings"):
            key = f"definitions/{short}.xml"
            if key not in lower:
                definitions[short] = {"found": False}
                continue
            doc = ET.fromstring(archive.read(lower[key]))
            rows = []
            for node in doc:
                name = node.attrib.get("name", "")
                if short in ("buildings", "lords") or any(
                    t.replace("_", "") in name.lower().replace("_", "") for t in TOKENS
                ):
                    rows.append({
                        "name": name, "attributes": dict(node.attrib),
                        "models": [dict(n.attrib) for n in node.findall("model")],
                        "lods": [dict(n.attrib) for n in node.findall("lod")],
                        "animationFamilies": [dict(n.attrib) for n in node.findall("animation")],
                    })
            definitions[short] = {"source": lower[key], "entries": rows}
        return {"source": str(path), "container": "ZIP with bytewise XOR 0x55",
                "entryCount": len(names), "selectedModelsAndClips": selected,
                "definitions": definitions,
                "animationArchives": [n for n in names if n.lower().endswith(".anim")
                                      and "character" in n.lower()]}


def sh2_inventory(path: Path):
    unitroot = path / "meshes/units"
    paths = sorted(p for p in unitroot.rglob("*") if p.is_file())
    chosen = [p for p in paths if any(t in p.name.lower() for t in
              ("light_cavalry", "horse_archer", "spearman"))]
    return {"source": str(path), "container": "Loose Granny .GR2, .uni, .aml and DDS files",
            "importStatus": "Granny conversion not implemented by current Vision importer",
            "selectedFiles": [{"path": str(p.relative_to(path)).replace("\\", "/"),
                               "bytes": p.stat().st_size} for p in chosen],
            "animationFileCount": sum("animations" in p.parts for p in paths)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "scope": "Asset/definition presence only; not import, animation or gameplay validation",
        "SHC2": archive_inventory(STEAM / "Stronghold Crusader 2/assets/assets.v"),
        "SH3": archive_inventory(STEAM / "Stronghold3/assets/core.v"),
        "SH2": sh2_inventory(STEAM / "Stronghold 2"),
    }
    (OUT / "inventory.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    lines = ["# Installed donor inventory", "",
             "Read-only inventory; file presence is not proof of successful import or mechanics.", ""]
    for game, data in result.items():
        if not isinstance(data, dict):
            continue
        lines += [f"## {game}", "", f"Source: `{data['source']}`", "",
                  f"Container: {data['container']}", ""]
        if game == "SH2":
            lines += [f"- `{f['path']}` ({f['bytes']} bytes)" for f in data["selectedFiles"]]
        else:
            lines += [f"- `{p}`" for p in data["selectedModelsAndClips"]
                      if p.lower().endswith(".high.model")]
            lines += ["", "### Named lord definitions", ""]
            lines += [f"- {e['name']}" for e in data["definitions"]["lords"].get("entries", [])]
        lines += [""]
    (OUT / "inventory.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({g: {"source": d["source"], "selected": len(d.get("selectedFiles", d.get("selectedModelsAndClips", [])))}
                      for g, d in result.items() if isinstance(d, dict)}, indent=2))


if __name__ == "__main__":
    main()
