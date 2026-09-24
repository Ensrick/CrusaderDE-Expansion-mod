"""UNIT-05j/05s/ART-15: pack a full rebake-v3 overlay (all 944 sources) into a new Hobilar atlas.

Every native name keeps its frozen v2 mapping (2,080 names, 944 sources). All 944 sources
come from the finished rebake overlay. Geometry gate: for every NON-attack source the new
finished alpha, team mask (R/G/B) and pivot must equal the INSTALLED atlas
(hobilar-knight-atlas-carry-upright-rear-v1) exactly - only colour/shading may change.
Attack sources are new motion and are reported, not compared. Writes a fresh candidate
directory; never touches the game.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hobilar_carry_pack", ROOT / "scripts/pack-hobilar-carry-overlay.py")
cp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cp)
INSTALLED = cp.CANDIDATES / "hobilar-knight-atlas-carry-upright-rear-v1"
INSTALLED_SHAS = {
    "atlas.png": "e929f7173f98aecb6982c9055391d09d8ffa99681056d7616a6b76e7b347015d",
    "atlas_m.png": "868cc65dae82d42f661be71da35ebcc97bedc85eddee89f77694b9cd36f3385a",
    "atlas.json": "3ea286e80dc45021d62488116ca9685561f5839229267c6e114fd0d223d4cbaa",
}
require, sha256, pixel_sha, read_json = cp.require, cp.sha256, cp.pixel_sha, cp.read_json


def installed_sources() -> dict[str, dict]:
    for filename, digest in INSTALLED_SHAS.items():
        require(sha256(INSTALLED / filename) == digest, f"Installed candidate {filename} changed")
    atlas = read_json(INSTALLED / "atlas.json")
    sources = {}
    with Image.open(INSTALLED / "atlas.png") as color, Image.open(INSTALLED / "atlas_m.png") as mask:
        for frame in atlas["frames"]:
            key = frame["sourceKey"]
            if key in sources:
                continue
            box = cp.frame_box(frame, color.height)
            sources[key] = {"color": color.crop(box), "mask": mask.crop(box),
                            "pivot": (frame["pivot"]["x"], frame["pivot"]["y"])}
    return sources


def load_rebake(root: Path, by_key: dict) -> dict:
    manifest = read_json(root / "rebake-overlay.json")
    require(manifest.get("schema") == "hobilar-rebake-v3-overlay-v1" and manifest.get("mode") == "full" and
            manifest.get("samples") == [64] and manifest.get("baseJobSha256") == cp.JOB_SHA,
            "Rebake overlay is not a full 64-sample render tied to the frozen v2 job")
    keyed = {}
    for entry in manifest["sources"]:
        key = entry["sourceKey"]
        require(key in by_key and key not in keyed, f"Unexpected/duplicate source {key}")
        paths = {kind: cp.verified_relative(root, entry[kind], f"{key} {kind}") for kind in ("color", "mask", "meta")}
        meta = read_json(paths["meta"])
        require(sorted(meta["nativeAliases"]) == sorted(r["name"] for r in by_key[key]), f"{key}: aliases differ")
        canvas, crop, size = meta["sourceCanvas"], meta["cropBoundsTopOrigin"], meta["cropSize"]
        require(canvas == [512, 512] and 0 < crop[0] < crop[2] < 512 and 0 < crop[1] < crop[3] < 512,
                f"{key}: canvas-clipped crop")
        origin = cp.valid_pair(meta["originalPivotBottomOrigin"], key)
        pivot = cp.valid_pair(meta["croppedPivotBottomOrigin"], key)
        ground_y = (1 - origin[1]) * canvas[1]
        expected = ((origin[0] * canvas[0] - crop[0]) / size[0], 1 - (ground_y - crop[1]) / size[1])
        require(all(abs(pivot[i] - expected[i]) < 1e-6 for i in (0, 1)), f"{key}: pivot lost ground anchor")
        with Image.open(paths["color"]) as c, Image.open(paths["mask"]) as m:
            color, mask = c.convert("RGBA"), m.convert("RGBA")
        cpx, mpx = np.asarray(color), np.asarray(mask)
        require(np.array_equal(cpx[:, :, 3], mpx[:, :, 3]) and not np.any(mpx[:, :, 2]) and
                np.any(mpx[:, :, 0]), f"{key}: alpha/blue/team invalid")
        keyed[key] = {"color": color, "mask": mask, "pivot": pivot, "clip": entry["donorClip"]}
    require(set(keyed) == set(by_key), f"Rebake covers {len(keyed)} of {len(by_key)} sources")
    return manifest, keyed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--split-attack-variants", action="store_true",
                        help="v5: attack_odd names (1296-1439) use their own '<key>-B' sources")
    parser.add_argument("--gate", choices=("installed-identical", "shield-moved"), default="installed-identical",
                        help="shield-moved (v4, UNIT-05r): non-attack rider+horse projected geometry must equal "
                             "the frozen v2 (raw meta flag); alpha/mask differences are reported, not failed")
    args = parser.parse_args()
    root, output = args.rebake.resolve(), args.output.resolve()
    require(output.is_relative_to(cp.CANDIDATES.resolve()) and not output.exists(),
            "Output must be a fresh directory inside Hobilar candidates")
    base_atlas, base_validation, by_key, _ = cp.validated_base()
    if args.split_attack_variants:
        # Remap: the odd (lance/banner) attack block gets the overhand '-B' sources.
        remapped = []
        by_key = {}
        for frame in base_atlas["frames"]:
            index = int(frame["name"].split("-")[1].rstrip("x"))
            key = frame["sourceKey"]
            if key.startswith("lc_stationary_attack_") and index >= 1296:
                frame = {**frame, "sourceKey": key + "-B"}
            remapped.append(frame)
            by_key.setdefault(frame["sourceKey"], []).append(frame)
        base_atlas = {**base_atlas, "frames": remapped}
    manifest, sources = load_rebake(root, by_key)
    installed = installed_sources()
    geometry = {"checked": 0, "alphaMismatchSources": [], "maskMismatchSources": [], "pivotMismatchSources": []}
    attack = [k for k, v in sources.items() if v["clip"] == "lc_stationary_attack"]
    report_split = bool(args.split_attack_variants)
    for key, item in sources.items():
        if item["clip"] == "lc_stationary_attack":
            continue
        old = installed[key]
        geometry["checked"] += 1
        new_c, old_c = np.asarray(item["color"]), np.asarray(old["color"])
        if new_c.shape != old_c.shape or not np.array_equal(new_c[:, :, 3], old_c[:, :, 3]):
            geometry["alphaMismatchSources"].append(key)
        if pixel_sha(item["mask"]) != pixel_sha(old["mask"]):
            geometry["maskMismatchSources"].append(key)
        if any(abs(item["pivot"][i] - old["pivot"][i]) > 1e-6 for i in (0, 1)):
            geometry["pivotMismatchSources"].append(key)
    report = {"schema": "hobilar-knight-atlas-pack-v1", "nativeFrames": 2080, "uniqueDirectRenders": 944,
              "pixelsPerUnit": cp.PPU, "jobSha256": cp.JOB_SHA,
              "targetPlanSha256": base_validation["targetPlanSha256"],
              "nativeAliasesSha256": base_validation["nativeAliasesSha256"],
              "rebakeOverlaySha256": sha256(root / "rebake-overlay.json"),
              "installedBaseline": {k: v for k, v in INSTALLED_SHAS.items()},
              "attackSourcesNewMotion": len(attack), "splitAttackVariants": report_split,
              "uniqueSources": len(sources),
              "nonAttackGeometryGate": {**geometry,
                                        "alphaMismatchCount": len(geometry["alphaMismatchSources"]),
                                        "maskMismatchCount": len(geometry["maskMismatchSources"]),
                                        "pivotMismatchCount": len(geometry["pivotMismatchSources"])}}
    if args.gate == "shield-moved":
        bad = []
        for key, item in sources.items():
            if item["clip"] == "lc_stationary_attack":
                continue
            raw_meta = read_json(root / "raw/meta" / f"{key}.json")  # non-attack keys only
            if not raw_meta.get("riderHorseShadowIdenticalToFrozenV2") or \
                    raw_meta.get("shield", {}).get("mode") != "native":
                bad.append(key)
        geometry["riderHorseNotIdentical"] = bad
        # Crops grow/shrink with the moved shield, so normalized pivots change; the ground
        # anchor itself is enforced per source in load_rebake.
        gate_ok = not bad
    else:
        gate_ok = not (geometry["alphaMismatchSources"] or geometry["maskMismatchSources"] or
                       geometry["pivotMismatchSources"])
    report["gateMode"] = args.gate
    report["nonAttackGeometryGate"]["pass"] = gate_ok
    if args.audit_only or not gate_ok:
        print(json.dumps({**report, "mode": "audit-only; no files written"}, indent=2, default=str))
        require(gate_ok, "Non-attack geometry changed; see report")
        return
    width, height, places = cp.choose_layout(sources, 8192)
    output.mkdir(parents=True)
    atlas, mask_atlas = Image.new("RGBA", (width, height)), Image.new("RGBA", (width, height))
    for key, item in sources.items():
        atlas.paste(item["color"], places[key])
        mask_atlas.paste(item["mask"], places[key])
    frames = []
    for old in base_atlas["frames"]:
        key = old["sourceKey"]
        sprite = sources[key]["color"]
        x, top = places[key]
        frames.append({**old, "rect": {"x": x, "y": height - top - sprite.height, "w": sprite.width,
                                       "h": sprite.height},
                       "pivot": {"x": sources[key]["pivot"][0], "y": sources[key]["pivot"][1]}})
    atlas.save(output / "atlas.png")
    mask_atlas.save(output / "atlas_m.png")
    atlas_json = {**base_atlas, "frames": frames,
                  "rebakeV3": {"overlaySha256": report["rebakeOverlaySha256"]}}
    (output / "atlas.json").write_text(json.dumps(atlas_json, indent=2) + "\n", encoding="utf-8")
    with Image.open(output / "atlas.png") as wc, Image.open(output / "atlas_m.png") as wm:
        for frame in frames:
            key = frame["sourceKey"]
            require(pixel_sha(wc.crop(cp.frame_box(frame, height))) == pixel_sha(sources[key]["color"]) and
                    pixel_sha(wm.crop(cp.frame_box(frame, height))) == pixel_sha(sources[key]["mask"]),
                    f"{frame['name']}: decoded atlas pixels changed")
    require(len({f["name"] for f in frames}) == 2080, "Native frame set differs")
    report.update({"atlasSize": [width, height], "atlasSha256": sha256(output / "atlas.png"),
                   "maskSha256": sha256(output / "atlas_m.png"),
                   "atlasJsonSha256": sha256(output / "atlas.json")})
    (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
