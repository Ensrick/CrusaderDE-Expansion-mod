"""Extract selected native DE Knight sprites (lance/banner family) as individual PNGs.

Reference art for Hobilar review sheets (UNIT-05j/ART-15). Reads resources.assets only,
writes ignored output/native-knight-probe/sprites/body_knight-N.png. Run with the bundled
Python 3.12 (UnityPy/_brotli are cp312), see HOBILAR_RUNTIME_ROUTE.md.

  <python312> runtime-research/extract_knight_reference_sprites.py 1104-1111 1296-1439
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
import UnityPy  # noqa: E402

ASSET = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition"
             r"\Stronghold Crusader Definitive Edition_Data\resources.assets")


def wanted(args):
    names = set()
    for arg in args:
        first, _, last = arg.partition("-")
        for i in range(int(first), int(last or first) + 1):
            names.add(f"body_knight-{i}")
    return names


def main():
    names = wanted(sys.argv[1:])
    out = ROOT / "output/native-knight-probe/sprites"
    out.mkdir(parents=True, exist_ok=True)
    env = UnityPy.load(str(ASSET))
    done = 0
    for obj in env.objects:
        if obj.type.name == "Sprite" and obj.peek_name() in names:
            obj.read().image.convert("RGBA").save(out / f"{obj.peek_name()}.png")
            done += 1
    print(f"extracted {done} of {len(names)} to {out}")


if __name__ == "__main__":
    main()
