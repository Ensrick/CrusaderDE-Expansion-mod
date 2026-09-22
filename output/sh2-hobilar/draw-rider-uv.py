"""Draw editable UV wireframe and an original-atlas alignment reference."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

here = Path(__file__).resolve().parent
source = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units\models\light_cavalry.dds")
spec = json.loads((here / "hobilar-rider-high-uv.json").read_text(encoding="utf-8"))
atlas = Image.open(source).convert("RGBA")
assert atlas.size == (256, 256), atlas.size
assert spec["importerFlipUVV"] is True

edges = set()
uvs = []
for mesh in spec["meshes"]:
    for face in mesh["faces"]:
        for start, end in zip(face, face[1:] + face[:1]):
            a = tuple(round(v, 6) for v in start)
            b = tuple(round(v, 6) for v in end)
            edges.add(tuple(sorted((a, b))))
            uvs.extend((start, end))

def point(uv, size):
    # Blender UV is bottom-left; image files are top-left. The importer already
    # flipped the donor's V coordinate, matching the successful render.
    return (round(uv[0] * size), round((1 - uv[1]) * size))

overlay = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
draw = ImageDraw.Draw(overlay)
for a, b in sorted(edges):
    draw.line((point(a, 256), point(b, 256)), fill=(0, 245, 255, 195), width=1)
overlay.save(here / "hobilar-rider-high-uv-wireframe-256.png")

scale = 4
native = atlas.resize((1024, 1024), Image.Resampling.NEAREST)
outlined = native.copy()
d = ImageDraw.Draw(outlined)
for a, b in sorted(edges):
    d.line((point(a, 1024), point(b, 1024)), fill=(20, 22, 28, 245), width=4)
for a, b in sorted(edges):
    d.line((point(a, 1024), point(b, 1024)), fill=(5, 238, 255, 255), width=2)

margin = 20
header = 72
sheet = Image.new("RGB", (1024 * 2 + margin * 3, 1024 + header + margin * 2), (36, 39, 44))
sheet.paste(native.convert("RGB"), (margin, header + margin))
sheet.paste(outlined.convert("RGB"), (1024 + margin * 2, header + margin))
d = ImageDraw.Draw(sheet)
font_path = Path(r"C:\Windows\Fonts\arial.ttf")
font = ImageFont.truetype(str(font_path), 30) if font_path.exists() else ImageFont.load_default()
d.text((margin, 20), "Native light_cavalry.dds (4x)", font=font, fill="white")
d.text((1024 + margin * 2, 20), "High GR2 UV, successful V flip (4x)", font=font, fill="white")
sheet.save(here / "hobilar-rider-uv-on-native-4x.png")
print(json.dumps({"meshCount": len(spec["meshes"]), "faceCount": sum(len(m["faces"]) for m in spec["meshes"]), "uniqueEdges": len(edges), "uvMin": [min(v[i] for v in uvs) for i in (0,1)], "uvMax": [max(v[i] for v in uvs) for i in (0,1)], "outputs": ["hobilar-rider-high-uv-wireframe-256.png", "hobilar-rider-uv-on-native-4x.png"]}, indent=2))
