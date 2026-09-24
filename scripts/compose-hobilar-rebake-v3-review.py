"""UNIT-05j/05s/ART-15 review sheets: installed Hobilar vs rebake v3, with the native Knight.

Sources are resolved by native Knight sprite name, exactly as the game asks for them:
* --old: installed atlas directory (atlas.png + atlas.json);
* --new: a packed candidate atlas directory OR a rebake-v3-* directory (finished sources);
* native Knight reference PNGs from output/native-knight-probe/sprites (lance/banner family).

Writes into --out:
* overview-8-facings.png   rows = native facings 0..7; idle | walk | canter | attack (mid-thrust)
                           each as installed / v3 / native Knight, 2x nearest;
* attack-strips-d<f>.png   per facing: installed row and v3 row, all 18 attack phases;
* attack-d<f>.gif          per facing: animated installed | v3 | native Knight, 18 phases.
Offline only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json"
NATIVE = ROOT / "output/native-knight-probe/sprites"
BG = (110, 109, 106)
SCALE = 1.5
WORLD = 64 / 82  # Hobilar PPU82 -> native Knight PPU64 at equal world size
BLOCKS = (("idle", "idle_odd", 0), ("walk", "move_a_odd", 0), ("canter", "move_b_odd", 0), ("attack", "attack_odd", 7))


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


class AtlasSource:
    def __init__(self, folder: Path):
        self.atlas = Image.open(folder / "atlas.png").convert("RGBA")
        data = json.loads((folder / "atlas.json").read_text(encoding="utf-8"))
        self.frames = {f["name"]: f for f in data["frames"]}

    def get(self, name: str) -> tuple[Image.Image, tuple[float, float]]:
        f = self.frames[name]
        r, h = f["rect"], self.atlas.height
        img = self.atlas.crop((r["x"], h - r["y"] - r["h"], r["x"] + r["w"], h - r["y"]))
        return img, (f["pivot"]["x"], f["pivot"]["y"])


class RebakeSource:
    """Finished rebake sources, falling back to the installed atlas for keys not rebaked."""

    def __init__(self, folder: Path, fallback: AtlasSource):
        self.folder, self.fallback = folder, fallback
        self.key_of = {name: f["sourceKey"] for name, f in fallback.frames.items()}

    def get(self, name: str):
        meta = self.folder / "finished/meta" / f"{self.key_of[name]}.json"
        if not meta.is_file():
            return None
        m = json.loads(meta.read_text(encoding="utf-8"))
        img = Image.open(self.folder / "finished" / m["outputs"]["color"]["file"]).convert("RGBA")
        return img, tuple(m["croppedPivotBottomOrigin"])


def native(name: str):
    path = NATIVE / f"{name}.png"
    if not path.is_file():
        return None
    img = Image.open(path).convert("RGBA")
    return img, (0.5, None)  # native pivot unknown here: bottom-centre aligned below


def place(canvas: Image.Image, item, anchor: tuple[int, int], scale: float = SCALE) -> None:
    """Paste so the sprite pivot lands on `anchor` (x, ground y); native: bottom-centre + margin.
    Hobilar sprites are resized by 64/82 so all three are at equal world scale."""
    if item is None:
        return
    img, pivot = item
    k = scale * (1.0 if pivot[1] is None else WORLD)
    img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))),
                     Image.LANCZOS if k < 1 else Image.NEAREST)
    if pivot[1] is None:
        x, y = anchor[0] - img.width // 2, anchor[1] - img.height + round(14 * scale)
    else:
        x = round(anchor[0] - pivot[0] * img.width)
        y = round(anchor[1] - (1 - pivot[1]) * img.height)
    canvas.alpha_composite(img, (max(0, x), max(0, y)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--label-new", default="v3")
    parser.add_argument("--peak-phase", type=int, default=7)
    opt = parser.parse_args()
    old = AtlasSource(opt.old)
    new = RebakeSource(opt.new, old) if (opt.new / "finished").is_dir() else AtlasSource(opt.new)
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    name = {(r["nativeBlock"], r["targetPhaseIndex"], r["nativeFacing"]): r["sprite"]
            for r in plan["records"] if not r["sprite"].endswith("x")}
    opt.out.mkdir(parents=True, exist_ok=True)
    small, big = font(14), font(18)
    cell_w, cell_h = int(170 * SCALE), int(150 * SCALE)
    cols = [(label, block, phase, who) for label, block, phase in BLOCKS for who in ("installed", opt.label_new, "native")]
    sheet = Image.new("RGBA", (60 + cell_w * len(cols), 60 + cell_h * 8), BG + (255,))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 6), "Hobilar installed 0.8.32 carry atlas vs rebake v3 vs native DE Knight (lance family), "
              f"equal world scale x{SCALE}. Attack column = phase {BLOCKS[3][2]}/17.", fill="white", font=big)
    for c, (label, block, phase, who) in enumerate(cols):
        draw.text((60 + c * cell_w + 4, 32), f"{label} {who}", fill="white", font=small)
    for facing in range(8):
        y0 = 60 + facing * cell_h
        draw.text((6, y0 + cell_h // 2), f"f{facing}", fill="white", font=big)
        for c, (label, block, phase, who) in enumerate(cols):
            sprite = name[(block, phase, facing)]
            item = old.get(sprite) if who == "installed" else new.get(sprite) if who == opt.label_new else native(sprite)
            place(sheet, item, (60 + c * cell_w + cell_w // 2, y0 + cell_h - 18))
    sheet.convert("RGB").save(opt.out / "overview-8-facings.png")
    for facing in range(8):
        col, row_h = 240, 215
        strip = Image.new("RGBA", (50 + 18 * col, 30 + 3 * row_h), BG + (255,))
        d = ImageDraw.Draw(strip)
        frames = []
        for p in range(18):
            sprite = name[("attack_odd", p, facing)]
            row = []
            for r, getter in enumerate((old.get, new.get, native)):
                item = getter(sprite)
                place(strip, item, (50 + p * col + col // 2, 30 + (r + 1) * row_h - 18), 1.0)
                row.append(item)
            frames.append(row)
            d.text((50 + p * col + 4, 8), f"p{p}", fill="white", font=small)
        for r, label in enumerate(("inst", opt.label_new, "Knight")):
            d.text((2, 30 + r * row_h + 10), label, fill="white", font=small)
        strip.convert("RGB").save(opt.out / f"attack-strips-d{facing}.png")
        gif = []
        for row in frames:
            frame = Image.new("RGBA", (3 * cell_w, cell_h + 24), BG + (255,))
            fd = ImageDraw.Draw(frame)
            for i, (item, label) in enumerate(zip(row, ("installed", opt.label_new, "native Knight"))):
                place(frame, item, (i * cell_w + cell_w // 2, cell_h))
                fd.text((i * cell_w + 6, 4), label, fill="white", font=small)
            gif.append(frame.convert("P", palette=Image.ADAPTIVE))
        gif[0].save(opt.out / f"attack-d{facing}.gif", save_all=True, append_images=gif[1:],
                    duration=90, loop=0)
    lighting_review(old, new, name, opt.out, opt.label_new)
    peak_review(old, new, name, opt.out, opt.label_new, opt.peak_phase)
    print(opt.out)


def peak_review(old, new, name, out: Path, label_new: str, phase: int) -> None:
    """Native Knight attack vs installed vs new Hobilar at the thrust peak, every facing,
    equal world scale (Hobilar x64/82), 3x nearest, common ground line."""
    scale = 3
    small, big = font(16), font(20)
    cols, cell_w, cell_h = 3, 190 * scale, 175 * scale
    sheet = Image.new("RGBA", (40 + cols * cell_w, 50 + 8 * cell_h), BG + (255,))
    d = ImageDraw.Draw(sheet)
    d.text((8, 8), f"Attack peak, native phase {phase}/17: native DE Knight | installed 0.8.32 | {label_new}. "
           "Equal world scale, 3x.", fill="white", font=big)
    for facing in range(8):
        sprite = name[("attack_odd", phase, facing)]
        y0 = 50 + facing * cell_h
        d.text((4, y0 + 10), f"f{facing}", fill="white", font=big)
        for c, (label, item) in enumerate((("native Knight", native(sprite)), ("installed", old.get(sprite)),
                                           (label_new, new.get(sprite)))):
            place(sheet, item, (40 + c * cell_w + cell_w // 2, y0 + cell_h - 20), scale)
            d.text((40 + c * cell_w + 6, y0 + 4), label, fill="white", font=small)
    sheet.convert("RGB").save(out / f"attack-peak-p{phase}-knight-vs-hobilar.png")


def lighting_review(old, new, name, out: Path, label_new: str) -> None:
    """Same layout as the Ranger's ART-15 lighting-review.png: per native facing one row;
    per action native Knight* | installed | new; 2x tiles with a 1x inset bottom-left;
    *native height-matched (PPU64 -> 82)."""
    bg, tile_bg, scale = (255, 255, 255), (190, 188, 178), 2
    small, big = font(15), font(20)
    actions = (("idle", "idle_odd", 0), ("walk", "move_a_odd", 0), ("canter", "move_b_odd", 0),
               ("attack p7", "attack_odd", 7))
    rows = []
    for facing in range(8):
        tiles = []
        for label, block, phase in actions:
            sprite = name[(block, phase, facing)]
            for who, item, k in (("native Knight*", native(sprite), 82 / 64),
                                 ("installed " + label, old.get(sprite), 1.0),
                                 (f"{label_new} " + label, new.get(sprite), 1.0)):
                if item is None:
                    tiles.append((who, None))
                    continue
                img = item[0]
                if k != 1.0:
                    img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
                big_img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
                tile = Image.new("RGBA", big_img.size, tile_bg + (255,))
                tile.alpha_composite(big_img)
                tile.alpha_composite(img, (0, tile.height - img.height))
                tiles.append((who, tile))
        rows.append(tiles)
    gap = 8
    widths = [sum((t.width if t else 120) + gap for _, t in r) for r in rows]
    heights = [max((t.height if t else 60) for _, t in r) + 40 for r in rows]
    sheet = Image.new("RGBA", (max(widths) + 20, sum(heights) + 60), bg + (255,))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 10), "ART-15/UNIT-05j/UNIT-05s Hobilar: native Knight (lance family)* | installed 0.8.32 | "
              f"rebake {label_new} (native-v7c light, attack, shaded pennant, shield). 2x tiles, 1x inset bottom left; "
              "*native height-matched (PPU64 vs 82).", fill="black", font=big)
    y = 50
    for facing, (row, h) in enumerate(zip(rows, heights)):
        draw.text((8, y), f"native facing {facing} (donor d{(facing - 3) % 8:02d})", fill="black", font=small)
        x = 8
        for who, tile in row:
            draw.text((x, y + 18), who, fill="black", font=small)
            if tile is not None:
                sheet.alpha_composite(tile, (x, y + 36))
                x += tile.width + gap
            else:
                x += 120 + gap
        y += h
    sheet.convert("RGB").save(out / "lighting-review.png")


if __name__ == "__main__":
    main()
