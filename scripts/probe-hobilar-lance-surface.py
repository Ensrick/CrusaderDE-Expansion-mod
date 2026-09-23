"""Read-only donor spear topology probe for physically attaching the idle pennant."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_lance_probe_helpers", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
motion, base = target.motion, target.base


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args(argv)
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if not out.is_relative_to(allowed) or out.exists():
        raise ValueError("Use a fresh output/sh2-hobilar/*.json file")
    if base.game_running():
        raise RuntimeError("SHCDE running; refusing even a hidden topology probe")
    job = json.loads((ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json")
                     .read_text(encoding="utf-8"))
    donor = Path(job["sourceHashes"]["geometry:lance"]["path"])
    if target.sha256(donor) != job["sourceHashes"]["geometry:lance"]["sha256"].lower():
        raise RuntimeError("Pinned SH2 donor spear changed")
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lance = motion.import_gr2(donor)
    meshes = [obj for obj in lance if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Expected one SH2 lance mesh")
    mesh = meshes[0].data
    result = {"schema": "hobilar-lance-surface-topology-v1", "donor": str(donor),
              "donorSha256": target.sha256(donor),
              "vertices": [{"index": v.index, "point": list(v.co)} for v in mesh.vertices],
              "edges": [list(edge.vertices) for edge in mesh.edges],
              "faces": [{"index": polygon.index, "vertices": list(polygon.vertices),
                         "material": polygon.material_index}
                        for polygon in mesh.polygons]}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_LANCE_SURFACE_PROBE=" + str(out), flush=True)


if __name__ == "__main__":
    main()
