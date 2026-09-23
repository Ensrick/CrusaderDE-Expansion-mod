"""Offline no-change and rejection fixture for pack-hobilar-idle-overlay.py.

Copies the 96 frozen *finished* idle sources into a temporary overlay, which
should reconstruct the same 2,080 decoded sprites without running Blender or
the game. The temporary directory is created and removed inside candidates.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/pack-hobilar-idle-overlay.py"
spec = importlib.util.spec_from_file_location("idle_overlay_packer", SCRIPT)
packer = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(packer)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(overlay: Path, output: Path, *options: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--overlay", str(overlay),
                           "--output", str(output), *options],
                          text=True, capture_output=True)


def write_manifest(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    _, _, by_key, idle = packer.validated_base()
    with tempfile.TemporaryDirectory(prefix="idle-overlay-fixture-", dir=packer.CANDIDATES) as temp_name:
        temp = Path(temp_name)
        overlay, output = temp / "overlay", temp / "atlas"
        for kind in ("color", "mask", "meta"):
            (overlay / kind).mkdir(parents=True)
        sources = []
        for key in sorted(idle):
            frozen = packer.read_json(packer.FROZEN_TARGET / "finished/meta" / f"{key}.json")
            color_in = packer.FROZEN_TARGET / "finished" / frozen["outputs"]["color"]["file"]
            mask_in = packer.FROZEN_TARGET / "finished" / frozen["outputs"]["mask"]["file"]
            color_rel, mask_rel, meta_rel = (f"color/{key}.png", f"mask/{key}_m.png",
                                             f"meta/{key}.json")
            color, mask, meta_path = overlay / color_rel, overlay / mask_rel, overlay / meta_rel
            shutil.copyfile(color_in, color)
            shutil.copyfile(mask_in, mask)
            meta = {name: frozen[name] for name in
                    ("sourceCanvas", "cropBoundsTopOrigin", "cropSize",
                     "originalPivotBottomOrigin", "croppedPivotBottomOrigin", "teamPixels")}
            meta.update({"schema": "hobilar-knight-idle-overlay-source-v1",
                         "sourceKey": key, "baseJobSha256": packer.JOB_SHA,
                         "pixelsPerUnit": packer.PPU,
                         "nativeAliases": [frame["name"] for frame in by_key[key]],
                         "outputs": {"color": {"sha256": sha(color)},
                                     "mask": {"sha256": sha(mask)}}})
            write_manifest(meta_path, meta)
            sources.append({"sourceKey": key,
                            "color": {"file": color_rel, "sha256": sha(color)},
                            "mask": {"file": mask_rel, "sha256": sha(mask)},
                            "meta": {"file": meta_rel, "sha256": sha(meta_path)}})
        manifest = {"schema": "hobilar-knight-idle-overlay-v1",
                    "baseJobSha256": packer.JOB_SHA,
                    "pixelsPerUnit": packer.PPU,
                    "baseAtlasSha256": packer.BASE_SHAS["atlas.png"],
                    "baseMaskSha256": packer.BASE_SHAS["atlas_m.png"],
                    "baseJsonSha256": packer.BASE_SHAS["atlas.json"],
                    "sources": sources}
        manifest_path = overlay / "idle-overlay.json"
        write_manifest(manifest_path, manifest)

        audit = command(overlay, output, "--audit-only")
        assert audit.returncode == 0, audit.stderr
        assert not output.exists(), "Audit-only unexpectedly wrote output"
        assert json.loads(audit.stdout)["idleOverlayValidation"]["idleSourcesChecked"] == 96

        manifest["sources"] = sources[:-1]
        write_manifest(manifest_path, manifest)
        missing = command(overlay, output, "--audit-only")
        assert missing.returncode != 0 and "exactly 96" in missing.stderr
        manifest["sources"] = sources
        manifest["sources"][0]["color"]["sha256"] = "0" * 64
        write_manifest(manifest_path, manifest)
        tampered = command(overlay, output, "--audit-only")
        assert tampered.returncode != 0 and "SHA-256 mismatch" in tampered.stderr
        manifest["sources"][0]["color"]["sha256"] = sha(overlay / sources[0]["color"]["file"])
        write_manifest(manifest_path, manifest)

        built = command(overlay, output)
        assert built.returncode == 0, built.stderr
        report = json.loads(built.stdout)
        assert report["idleOverlayValidation"]["nonIdleAliasesPreserved"] == 1696
        assert report["idleOverlayValidation"]["idleAliasesChecked"] == 384
        assert report["pixelsPerUnit"] == 82.0
        assert sha(output / "atlas.png") == packer.BASE_SHAS["atlas.png"], \
            "No-change fixture altered frozen beauty atlas bytes"
        assert sha(output / "atlas_m.png") == packer.BASE_SHAS["atlas_m.png"], \
            "No-change fixture altered frozen mask atlas bytes"
        print(json.dumps({"status": "pass", "idleSources": 96, "idleAliases": 384,
                          "nonIdleAliases": 1696, "noChangeAtlasBytesIdentical": True,
                          "invalidCountRejected": True, "hashMutationRejected": True}, indent=2))


if __name__ == "__main__":
    main()
