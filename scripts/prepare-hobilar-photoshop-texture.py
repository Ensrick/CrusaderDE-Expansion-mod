"""Expose the SH2 Hobilar rider atlas RGB for ordinary image editors.

Stronghold 2 stores specular intensity, not opacity, in the light_cavalry DDS
alpha channel. A direct RGBA PNG decode therefore hides the rider's torso in
editors that interpret alpha as transparency. This script leaves the original
package untouched and creates a separate, fully opaque RGB editing copy.
"""

from pathlib import Path
from PIL import Image


HOME = Path.home()
SOURCE = (
    HOME
    / "Downloads"
    / "Hobilar_Vanilla_Textures_2026-09-22"
    / "Original_DDS"
    / "light_cavalry.dds"
)
DESTINATION = HOME / "Downloads" / "Hobilar_Photoshop_Editing"


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    DESTINATION.mkdir(parents=True, exist_ok=True)

    with Image.open(SOURCE) as original:
        rgba = original.convert("RGBA")

    opaque = rgba.copy()
    opaque.putalpha(255)
    opaque_path = DESTINATION / "light_cavalry_RGB_OPAQUE_EDIT.png"
    opaque.save(opaque_path)

    alpha_path = DESTINATION / "light_cavalry_ORIGINAL_SPECULAR_ALPHA.png"
    rgba.getchannel("A").save(alpha_path)

    (DESTINATION / "README.txt").write_text(
        "HOBILAR RIDER TEXTURE FOR PHOTOSHOP\n\n"
        "Edit light_cavalry_RGB_OPAQUE_EDIT.png. Its RGB pixels are exactly the\n"
        "original rider atlas, but alpha is forced to 255 so Photoshop shows\n"
        "the full body. The brown torso/coat occupies the upper-right of the\n"
        "256x256 image, approximately x=126..255, y=0..151; the lower coat is\n"
        "below it, approximately x=153..255, y=152..230.\n\n"
        "Make two copies with the same white tabard and identical alignment:\n"
        "one with a red cross, one without. Save both as 256x256 PNG. Leave\n"
        "their alpha fully opaque. We will restore the original specular alpha\n"
        "from light_cavalry_ORIGINAL_SPECULAR_ALPHA.png in the build pipeline.\n\n"
        "The unmodified source DDS and direct decode remain in the separate\n"
        "Hobilar_Vanilla_Textures_2026-09-22 folder. Do not edit that folder.\n",
        encoding="utf-8",
    )
    print(opaque_path)
    print(alpha_path)


if __name__ == "__main__":
    main()
