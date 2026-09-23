"""Rebuild or verify the local SC2 Men-at-Arms semantic UV/team-art candidate.

Run with Python 3.13 plus NumPy and Pillow. This uses only installed donor
archives and offline CPU image processing; no Blender, game, or desktop launch.
Source model/textures and rendered candidate stay under output/ and should not
be committed. Existing complete candidates are verified, never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "scripts/men_at_arms_2d"
OUTPUT = ROOT / "output/shc2-men-at-arms"
SOURCE = OUTPUT / "2d-sources-v1"
GUIDE = OUTPUT / "uv-guide-v1"
CANDIDATE = OUTPUT / "2d-candidates/maa-team-source-v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(script: Path, *args: str) -> None:
    print(f"Running {script.relative_to(ROOT)}", flush=True)
    subprocess.run([sys.executable, str(script), *args], cwd=ROOT, check=True)


def verify() -> None:
    if not (GUIDE / "semantic-uv-guide.json").is_file():
        raise FileNotFoundError(GUIDE / "semantic-uv-guide.json")
    if not (CANDIDATE / "manifest.json").is_file():
        raise FileNotFoundError(CANDIDATE / "manifest.json")
    guide = json.loads((GUIDE / "semantic-uv-guide.json").read_text())
    candidate = json.loads((CANDIDATE / "manifest.json").read_text())
    checks = [
        (GUIDE / "man_of_arms.high.model", guide["model"]["sha256"]),
        (SOURCE / "man_of_arms-unaltered-decode.png", guide["diffuse"]["sha256"]),
        (GUIDE / "semantic-uv-contact.png", guide["contact"]["sha256"]),
        (GUIDE / "tunic_front-uvmask.png", guide["frontTunic"]["maskSha256"]),
        (CANDIDATE / candidate["neutralDiffuse"], candidate["neutralDiffuseSha256"]),
        (CANDIDATE / candidate["teamMask"], candidate["teamMaskSha256"]),
        (CANDIDATE / "maa-team-review-contact.png", candidate["contactSha256"]),
    ]
    for path, expected in checks:
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Missing or changed artifact: {path}")
    for group in ("sleeve_x_positive", "sleeve_x_negative", "trouser_x_positive", "trouser_x_negative"):
        row = guide["semanticGroups"][group]
        path = Path(row["mask"])
        if not path.is_file() or sha256(path) != row["maskSha256"]:
            raise ValueError(f"Missing or changed semantic UV mask: {path}")
    print(json.dumps({"verified": True, "guide": str(GUIDE / "semantic-uv-guide.json"),
                      "candidate": str(CANDIDATE / "manifest.json"),
                      "contact": str(CANDIDATE / "maa-team-review-contact.png")}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Only validate existing artifacts")
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    if (GUIDE / "semantic-uv-guide.json").exists() and (CANDIDATE / "manifest.json").exists():
        verify()
        return
    if GUIDE.exists() or CANDIDATE.exists():
        parser.error("Partial output already exists; inspect it before rebuilding in a new versioned folder")
    if not SOURCE.exists():
        run(ROOT / "scripts/prepare-men-at-arms-2d-sources.py")
    run(HERE / "extract_model.py")
    run(ROOT / "read_ranger_model.py", str(GUIDE / "man_of_arms.high.model"),
        str(GUIDE / "man_of_arms-model.json"))
    for name in ("render_uv_analysis.py", "torso_uv_overlap.py", "clothing_uv_islands.py",
                 "chest_xz_to_uv.py", "make_semantic_contact.py", "write_semantic_guide.py",
                 "build_team_source.py"):
        run(HERE / name)
    verify()


if __name__ == "__main__":
    main()
