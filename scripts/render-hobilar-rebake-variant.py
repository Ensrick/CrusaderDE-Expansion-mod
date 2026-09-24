"""UNIT-05m/p: render one coat/pennant variant of the Hobilar rebake (v5 pose) unchanged.

Wraps scripts/render-hobilar-rebake-v3.py WITHOUT editing it: every argument after `--` except
`--variant` / `--mask-from` is passed through, so the pose, spear, shield, light, pennant cloth,
procedural attacks and all its geometry asserts are exactly the renderer's own. Two hooks:

* after the scene is built, `hobilar_variants.apply_variant` re-textures the horse with the
  ART-HOB-004 coat (hash-checked) and, for a plain variant, hides every pennant mesh (the donor
  flag and each per-frame draped bake) in BOTH colour and mask renders: a real render without
  the flag, never masked-out pixels;
* `--mask-from DIR`: the team mask does not depend on the coat, so a coat variant may copy the
  mask of the same key from a reference raw dir of the same pennant state (brown) instead of
  rendering it. The copy is byte-identical and recorded in the raw meta hash as usual.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import hobilar_variants  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def take(flag: str) -> str | None:
    if flag not in argv:
        return None
    index = argv.index(flag)
    value = argv[index + 1]
    del argv[index:index + 2]
    return value


variant_name = take("--variant")
mask_from = take("--mask-from")
if not variant_name:
    raise SystemExit("--variant <coat>-<pennant|plain> is required")
VARIANT = hobilar_variants.resolve(variant_name)
MASK_FROM = Path(mask_from).resolve() if mask_from else None
sys.argv = [sys.argv[0], "--"] + argv

spec = importlib.util.spec_from_file_location("hobilar_rebake_v3", ROOT / "scripts/render-hobilar-rebake-v3.py")
rebake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rebake)

SCENES: list = []
_original_init = rebake.hs.HobilarScene.__init__


def _init(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    SCENES.append(self)
    report = hobilar_variants.apply_variant(self.groups, VARIANT, manage_flag=False)
    if report["horseTextureNodes"] < 1:
        raise RuntimeError(f"Coat texture not applied: {report}")


rebake.hs.HobilarScene.__init__ = _init
_original_render = rebake.base.render_png
STATS = {"rendered": 0, "maskCopied": 0, "flagHidden": 0}


def _render(path: Path) -> None:
    scene = SCENES[-1]
    hobilar_variants.apply_variant(scene.groups, VARIANT, manage_flag=False)  # idempotent
    if not VARIANT["pennant"]:
        for obj in bpy.data.objects:
            if obj.type == "MESH" and (obj in scene.flag or obj.name.startswith("HobilarIdleDrapedPennant")):
                obj.hide_render = True
                STATS["flagHidden"] += 1
    path = Path(path)
    if MASK_FROM is not None and path.parent.name == "mask":
        source = MASK_FROM / "mask" / path.name
        if not source.is_file():
            raise FileNotFoundError(f"--mask-from lacks {source}")
        shutil.copyfile(source, path)
        STATS["maskCopied"] += 1
        return
    _original_render(path)
    STATS["rendered"] += 1


rebake.base.render_png = _render

if __name__ == "__main__":
    opt = rebake.arguments()
    out = opt.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    record = out / "variant.json"
    info = {"schema": "hobilar-rebake-variant-v1", "variant": VARIANT["record"],
            "maskFrom": str(MASK_FROM) if MASK_FROM else None,
            "renderer": "scripts/render-hobilar-rebake-v3.py",
            "rendererSha256": rebake.target.sha256(ROOT / "scripts/render-hobilar-rebake-v3.py"),
            "sceneSha256": rebake.target.sha256(ROOT / "scripts/hobilar_scene.py")}
    if record.is_file():
        previous = json.loads(record.read_text(encoding="utf-8"))
        if previous["variant"] != info["variant"] or previous["rendererSha256"] != info["rendererSha256"]:
            raise RuntimeError(f"{out} belongs to another variant or renderer version")
    else:
        record.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    rebake.main()
    print("HOBILAR_VARIANT_STATS=" + json.dumps({"variant": VARIANT["name"], "action": opt.action, **STATS}),
          flush=True)
