"""UNIT-05m/p bake parameters: horse coat texture and pennant on/off as render-job inputs.

Pure-Python part (no bpy): the eight appearance names used by the runtime
(runtime-research/HobilarAppearance.cs) and the four ART-HOB-004 coat textures pinned by
SHA-256. Blender part (bpy imported lazily): `apply_variant(groups, variant)` re-textures the
horse and, for a pennant-less variant, removes the flag from BOTH the colour and mask renders,
so plain variants are real renders without the cloth, never masked-out pixels.

Integration contract for a renderer (e.g. the UNIT-05l mounted-carry renderer once approved):
  1. accept `--variant <coat>-<pennant|plain>` (default: none = current behaviour);
  2. call `variant = hobilar_variants.resolve(name)` before rendering; it verifies the coat hash;
  3. call `hobilar_variants.apply_variant(groups, variant)` after the beauty materials are set
     AND again after the mask materials are set (it only touches the horse and the flag);
  4. record `variant["record"]` in each raw meta JSON and in the job's sourceHashes;
  5. skip pennant registration/drape asserts when `variant["pennant"]` is False.
Only the coat texture and flag visibility change; rider, spear, camera, lights, pivots, masks of
the rider and the compact shadow (which already excludes the flag) are untouched.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COAT_DIR = ROOT / "output/sh2-hobilar/2d-candidates/unit-05m-black-tail-v2"
# ART-HOB-004 (HOBILAR_CODEX_2D_DELIVERIES.md), verified 2026-09-23 before use.
COATS = {
    "brown": ("horse-brown-black-tail-v2.png", "275115BAAEB4C0E16F7667ADE7B0951D0188CF716EB028B8C8A4F6D887F981F0"),
    "grey": ("horse-grey-black-tail-v2.png", "C85EBFE8D758254BB144ADC77F0726CBB542D44052E81462C900E7F39D117165"),
    "white": ("horse-white-black-tail-v2.png", "5FA7BDFB3CE5B65A7617C425E2885BBE9B64E611759F204093D9BB8B309594A9"),
    "black": ("horse-black-black-tail-v2.png", "E8F1E284EC0D44C3A49F67760918E7B910A18D910BBA210F274C52CB54437EA5"),
}
# Same order and names as HobilarAppearance.Name(): coat bits 0-1, pennant bit 2.
NAMES = tuple(f"{coat}-{state}" for state in ("plain", "pennant") for coat in COATS)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def resolve(name: str) -> dict:
    """Validate a variant name and its pinned coat texture; returns the job input record."""
    coat, _, state = name.partition("-")
    if coat not in COATS or state not in ("pennant", "plain"):
        raise ValueError(f"Unknown Hobilar variant {name!r}; expected one of {', '.join(NAMES)}")
    file_name, expected = COATS[coat]
    path = COAT_DIR / file_name
    if not path.is_file():
        raise FileNotFoundError(f"Missing ART-HOB-004 coat texture: {path}")
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"ART-HOB-004 coat hash changed for {coat}: {actual} != {expected}")
    pennant = state == "pennant"
    return {"name": name, "coat": coat, "pennant": pennant, "coatTexture": path,
            "appearanceByte": list(COATS).index(coat) | (4 if pennant else 0),
            "record": {"name": name, "coat": coat, "pennant": pennant,
                       "coatTexture": {"path": str(path), "sha256": expected},
                       "source": "ART-HOB-004"}}


def apply_variant(groups: dict, variant: dict, manage_flag: bool = True) -> dict:
    """Re-texture the horse and set flag visibility. Call after each material pass.

    manage_flag=False leaves the flag's visibility to the caller for pennant variants (a renderer
    that hides the donor flag in favour of a baked copy); plain variants are always hidden."""
    import bpy  # type: ignore  # noqa: F401 - only valid inside Blender

    horse_meshes = [obj for obj in groups["horse"] if obj.type == "MESH"]
    if not horse_meshes:
        raise RuntimeError("No horse mesh to re-texture")
    retextured = 0
    for obj in horse_meshes:
        for material in obj.data.materials:
            if material is None or not material.use_nodes:
                continue
            for node in material.node_tree.nodes:
                # Beauty pass: the native diffuse node. Mask pass uses emission materials with
                # no image on the horse, which this leaves alone (horse stays non-team).
                if node.type == "TEX_IMAGE" and node.image is not None and (
                        node.label == "HobilarCoat" or
                        "horse_light_cavalry" in Path(node.image.filepath).name.lower()):
                    node.label = "HobilarCoat"  # found again on the next variant
                    image = bpy.data.images.load(str(variant["coatTexture"]), check_existing=True)
                    image.alpha_mode = "CHANNEL_PACKED"
                    node.image = image
                    retextured += 1
    flag_meshes = [obj for obj in groups.get("flag", []) if obj.type == "MESH"]
    for obj in flag_meshes:
        if variant["pennant"] and not manage_flag:
            continue
        obj.hide_render = not variant["pennant"]
        if manage_flag:  # a renderer that still evaluates the flag geometry keeps it in the viewport
            obj.hide_viewport = not variant["pennant"]
    return {"variant": variant["name"], "horseTextureNodes": retextured,
            "flagMeshesHidden": 0 if variant["pennant"] else len(flag_meshes)}


if __name__ == "__main__":
    for item in NAMES:
        print(item, resolve(item)["appearanceByte"], "OK")
