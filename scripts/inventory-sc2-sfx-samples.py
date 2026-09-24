"""Read SC2 FSB sample names without decoding or playing audio.

Useful for checking whether a named FMOD event has a standalone clip worth
staging for the Men-at-Arms. Source banks remain in the owner's game install.

    py -3.13 scripts/inventory-sc2-sfx-samples.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
from fmod_toolkit.fmod import pyfmodex  # noqa: E402

DEFAULT_SHC2 = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2")
BANKS = ("sfx_military.fsb", "sfx_military_01.fsb", "sfx_military_group.fsb",
         "sfx_projectile.fsb", "sfx_patch_05.fsb")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shc2", type=Path, default=DEFAULT_SHC2)
    ap.add_argument("--out", type=Path, default=ROOT / "output/men-at-arms-audio/sfx-sample-inventory.json")
    args = ap.parse_args()
    system = pyfmodex.System()
    system.output = pyfmodex.enums.OUTPUTTYPE.NOSOUND
    system.init(1, pyfmodex.flags.INIT_FLAGS.NORMAL, None)
    inventory = {}
    try:
        for filename in BANKS:
            path = args.shc2 / "assets/sound" / filename
            raw = path.read_bytes()
            sound = system.create_sound(
                raw, pyfmodex.flags.MODE.OPENMEMORY,
                exinfo=pyfmodex.structure_declarations.CREATESOUNDEXINFO(length=len(raw)),
            )
            try:
                names = []
                for index in range(sound.num_subsounds):
                    sample = sound.get_subsound(index)
                    try:
                        name = sample.name
                        names.append(name.decode("utf-8") if isinstance(name, bytes) else name)
                    finally:
                        sample.release()
                inventory[filename] = names
            finally:
                sound.release()
    finally:
        system.release()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    print(json.dumps({"banks": {name: len(samples) for name, samples in inventory.items()},
                      "out": str(args.out)}, indent=2))


if __name__ == "__main__":
    main()
