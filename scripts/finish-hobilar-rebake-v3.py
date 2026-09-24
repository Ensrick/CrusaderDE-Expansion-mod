"""UNIT-05j/05s/ART-15: finish rebake-v3 raw renders with the unchanged v2 finishing recipe.

Runs finish-hobilar-production.finish_frame (compact shadow, crop, team R, native cutaway G)
on every raw key in a rebake-v3-* directory and writes finished/ plus rebake-overlay.json.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN_JOB_SHA256 = "59b3065b72016ef3e30cca91484535c5575577bf7598ae4f22e657f9ba8de8f8"
TARGET = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923"
BASE = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923"
CLIPS = {"lc_idle_1": 96, "lc_walk": 256, "lc_canter": 256, "lc_stationary_attack": 144, "lc_death": 192}

spec = importlib.util.spec_from_file_location("hobilar_v3_finish_helpers",
                                              ROOT / "scripts/finish-hobilar-production.py")
semantic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(semantic)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebake", type=Path, required=True)
    opt = parser.parse_args()
    root = opt.rebake.resolve()
    require(root.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) and
            root.name.startswith(("rebake-v3-", "rebake-v4-", "rebake-v5-")) and root.is_dir(), "Expected output/sh2-hobilar/rebake-v3-* or v4-*")
    top = root / "rebake-overlay.json"
    require(not top.exists(), "Refusing to overwrite a finished rebake overlay")
    require(sha256(TARGET / "job.json") == FROZEN_JOB_SHA256, "Frozen v2 job changed")
    by_key: dict[str, list[str]] = defaultdict(list)
    for frame in read_json(BASE / "atlas.json")["frames"]:
        by_key[frame["sourceKey"]].append(frame["name"])
    plan = read_json(Path(read_json(TARGET / "job.json")["plan"]))
    records = {r["renderKey"]: r for r in plan["records"]}
    manifests = {path.stem.removeprefix("manifest-"): read_json(path)
                 for path in sorted(root.glob("manifest-*.json"))}
    require(bool(manifests), "No completed rebake manifests")
    raw, finished = root / "raw", root / "finished"
    for child in ("color", "mask", "meta"):
        (finished / child).mkdir(parents=True, exist_ok=True)
    entries = []
    modes = {m["mode"] for m in manifests.values()}
    samples = {m["samples"] for m in manifests.values()}
    for name, manifest in manifests.items():
        clip = manifest["action"]
        keys = manifest["keys"]
        suffix = "-B" if name.endswith("-B") else ""
        if manifest["mode"] == "full":
            require(set(keys) == {k + suffix for k, r in records.items() if r["donorClip"] == clip} and
                    len(set(keys)) == CLIPS[clip], f"{name}: full manifest incomplete")
        for key in sorted(keys):
            base_key = key.removesuffix("-B")
            record = records[base_key]
            raw_meta_path = raw / "meta" / f"{key}.json"
            raw_meta = read_json(raw_meta_path)
            variant = raw_meta.get("attackVariant")
            expected_aliases = by_key[base_key] if variant in (None, "both") else [
                n for n in by_key[base_key] if (int(n.split("-")[1].rstrip("x")) >= 1296) == (variant == "B")]
            require(raw_meta["schema"] == "hobilar-rebake-v3-raw-v1" and raw_meta["key"] == key and
                    sorted(raw_meta["nativeAliases"]) == sorted(expected_aliases) and
                    raw_meta["pixelsPerUnit"] == 82.0, f"Raw rebake meta differs: {key}")
            frozen_meta = read_json(TARGET / "finished/meta" / f"{base_key}.json")
            require(all(abs(raw_meta["pivotBottomOrigin"][i] -
                            frozen_meta["originalPivotBottomOrigin"][i]) < 1e-7 for i in (0, 1)),
                    f"Ground pivot differs: {key}")
            virtual = {"key": key, "action": clip, "direction": record["donorDirection"],
                       "sampleIndex": record["targetPhaseIndex"], "timeSeconds": record["donorTimeSeconds"],
                       "sourceFrames": record["sourceFrames"],
                       "groundPivotBottomOriginNormalized": record["groundPivotBottomOriginNormalized"]}
            meta = semantic.finish_frame(virtual, raw_meta, raw, finished, 82.0, FROZEN_JOB_SHA256,
                                         sha256(raw_meta_path))
            meta.update({"schema": "hobilar-rebake-v3-source-v1", "sourceKey": key,
                         "baseJobSha256": FROZEN_JOB_SHA256, "pixelsPerUnit": 82.0,
                         "nativeAliases": raw_meta["nativeAliases"], "donorClip": clip,
                         "attackVariant": variant,
                         "sourceRawMetaSha256": sha256(raw_meta_path)})
            meta_path = finished / "meta" / f"{key}.json"
            meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
            entries.append({"sourceKey": key, "donorClip": clip,
                            "color": {"file": str((finished / meta["outputs"]["color"]["file"]).relative_to(root)),
                                      "sha256": meta["outputs"]["color"]["sha256"]},
                            "mask": {"file": str((finished / meta["outputs"]["mask"]["file"]).relative_to(root)),
                                     "sha256": meta["outputs"]["mask"]["sha256"]},
                            "meta": {"file": str(meta_path.relative_to(root)), "sha256": sha256(meta_path)}})
    top.write_text(json.dumps({"schema": "hobilar-rebake-v3-overlay-v1",
                               "status": "finished offline source art; no atlas or game install",
                               "mode": "full" if modes == {"full"} else "proof",
                               "samples": sorted(samples), "baseJobSha256": FROZEN_JOB_SHA256,
                               "pixelsPerUnit": 82.0,
                               "actionManifests": {c: sha256(root / f"manifest-{c}.json") for c in manifests},
                               "sources": entries}, indent=2) + "\n", encoding="utf-8")
    print(f"HOBILAR_REBAKE_OVERLAY={top} sources={len(entries)}", flush=True)


if __name__ == "__main__":
    main()
