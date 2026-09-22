"""Extract the unmodified DE Barracks frame and seven stock portrait references.

Reads the user's installed game; writes only to an output directory. The crop
coordinates are pinned to the locally validated UI-MasterAtlas layout. No game
process is launched, and no installed file is changed.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))  # Local UnityPy installation, if present.
try:
    import UnityPy
except ImportError as exc:
    raise SystemExit(
        "UnityPy or a binary dependency is unavailable in this interpreter; "
        "use the bundled Python runtime or install UnityPy==1.25.3: " + str(exc)
    ) from exc

GAME_ASSETS = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition"
    r"\Stronghold Crusader Definitive Edition_Data\globalgamemanagers.assets"
)
RECTANGLES = {
    "barracks-background": ("UI-HUD 005", 2, 433, 1600, 390),
    "archer": ("UI-Buttons O001", 3668, 6480, 106, 239),
    "spearman": ("UI-Buttons O004", 5148, 2994, 127, 209),
    "maceman": ("UI-Buttons O007", 5474, 3205, 112, 222),
    "crossbowman": ("UI-Buttons O010", 6943, 2967, 120, 188),
    "pikeman": ("UI-Buttons O013", 3378, 5210, 87, 236),
    "swordsman": ("UI-Buttons O016", 2545, 3491, 107, 201),
    "knight": ("UI-Buttons O019", 3668, 7934, 133, 220),
}
EXPECTED_FRAME_SHA256 = "688a6dd86ba7287b4901c5caca4039ec216152316e41c73e7615e4c5c717c901"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-assets", type=Path, default=GAME_ASSETS)
    parser.add_argument("--output-dir", type=Path,
                        default=ROOT / "output/ui-capacity-review/assets")
    parser.add_argument("--allow-changed-atlas", action="store_true",
                        help="Allow a Barracks crop hash different from the pinned DE reference")
    args = parser.parse_args()
    if not args.game_assets.is_file():
        parser.error(f"Game asset file is missing: {args.game_assets}")
    env = UnityPy.load(str(args.game_assets))
    texture = next((obj.read() for obj in env.objects
                    if obj.type.name == "Texture2D" and obj.peek_name() == "UI-MasterAtlas"), None)
    if texture is None:
        raise RuntimeError("UI-MasterAtlas was not found in the installed game asset file")
    atlas = texture.image.convert("RGBA")
    encoded: dict[str, bytes] = {}
    records = []
    for name, (key, x, y, width, height) in RECTANGLES.items():
        if x + width > atlas.width or y + height > atlas.height:
            raise ValueError(f"{key} rectangle exceeds the {atlas.size} source atlas")
        image = atlas.crop((x, y, x + width, y + height))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        data = buffer.getvalue()
        encoded[name] = data
        records.append({"name": name, "key": key, "sourceRect": [x, y, width, height],
                        "size": [width, height], "sha256": sha256(data)})
    frame_sha = sha256(encoded["barracks-background"])
    if frame_sha != EXPECTED_FRAME_SHA256 and not args.allow_changed_atlas:
        raise ValueError("Native Barracks crop differs from the pinned DE build: " + frame_sha)
    out = args.output_dir.resolve()
    # Never overwrite a different existing crop by accident. A new game build
    # belongs in a separate candidate directory for visual inspection.
    for name, data in encoded.items():
        target = out / f"{name}.png"
        if target.exists() and target.read_bytes() != data:
            raise FileExistsError(f"Existing extracted crop differs: {target}; choose a new --output-dir")
    out.mkdir(parents=True, exist_ok=True)
    for name, data in encoded.items():
        (out / f"{name}.png").write_bytes(data)
    manifest = {"gameAssets": str(args.game_assets.resolve()),
                "gameAssetsSHA256": file_sha256(args.game_assets),
                "texture": "UI-MasterAtlas", "atlasSize": list(atlas.size),
                "unityPyVersion": getattr(UnityPy, "__version__", "unknown"),
                "expectedFrameSHA256": EXPECTED_FRAME_SHA256,
                "records": records}
    (out / "native-barracks-extraction.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(json.dumps({"outputDir": str(out), "frameSHA256": frame_sha,
                      "portraits": len(records) - 1, "atlasSize": list(atlas.size)}))


if __name__ == "__main__":
    main()
