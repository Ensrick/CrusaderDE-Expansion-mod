"""Build a front-facing full-body Barracks icon from the actual donor render."""
from pathlib import Path
import hashlib, json
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/ranger-barracks-level/fullbody-barracks'
SOURCE = ROOT / 'output/ranger-barracks-level/front_level0-red.png'
TARGET = ROOT / 'ui-research/Assets/ranger-barracks-fullbody.png'
HOVER_TARGET = ROOT / 'ui-research/Assets/ranger-barracks-fullbody-hover.png'


def opaque_mean_luma(image):
    """Measure the solid figure, excluding its translucent antialiasing."""
    pixels = [(.2126 * r + .7152 * g + .0722 * b)
              for r, g, b, a in image.get_flattened_data() if a >= 230]
    assert pixels
    return sum(pixels) / len(pixels)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = Image.open(SOURCE).convert('RGBA')
    bbox = source.getchannel('A').getbbox()
    assert bbox and source.size == (238, 422)
    cropped = source.crop(bbox)
    # Match the native portrait source width (~106px), retaining the entire body.
    body_size = (106, round(cropped.height * 106 / cropped.width))
    body = cropped.resize(body_size, Image.Resampling.LANCZOS)
    pad = 3
    canvas = Image.new('RGBA', (body.width + pad * 2, body.height + pad * 2))
    canvas.paste(body, (pad, pad))
    a = canvas.getchannel('A')
    # A 1.33px radius at native source scale, antialiased at 3x. One union stroke
    # behind the silhouette; no accumulated darkness and no repainting the body.
    aa = 3
    large = a.resize((a.width * aa, a.height * aa), Image.Resampling.BICUBIC)
    expanded = large.filter(ImageFilter.MaxFilter(9)).resize(a.size, Image.Resampling.LANCZOS)
    stroke_alpha = expanded.point(lambda value: round(value * .72))
    outline = Image.new('RGBA', canvas.size, (30, 27, 19, 0))
    outline.putalpha(stroke_alpha)
    finished = Image.alpha_composite(outline, canvas)
    # The game's own UI-Buttons O016/O017 swordsman hover pair retains its pose
    # and size while raising mean figure luminance by about 19%. Apply the same
    # measured gain to this actual Ranger render; leave its silhouette and dark
    # outline untouched so the hover source swaps like a native Sprite2.
    rgb = [channel.point(lambda value: min(255, round(value * 1.19)))
           for channel in canvas.split()[:3]]
    hover_body = Image.merge('RGBA', (*rgb, a))
    hovered = Image.alpha_composite(outline, hover_body)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    finished.save(TARGET)
    hovered.save(HOVER_TARGET)
    assert hovered.size == finished.size
    assert hovered.getchannel('A').tobytes() == finished.getchannel('A').tobytes()
    assert all(oa >= ba for oa, ba in zip(finished.getchannel('A').tobytes(), a.tobytes()))
    assert all(dst == src for src, dst in zip(canvas.get_flattened_data(), finished.get_flattened_data()) if src[3] == 255)
    # The full render alpha bounds are used: no lower-leg, boot, weapon or hand crop.
    source_opaque = sum(value > 0 for value in source.getchannel('A').tobytes())
    retained_opaque = sum(value > 0 for value in cropped.getchannel('A').tobytes())
    assert source_opaque == retained_opaque
    proof = {'source': str(SOURCE), 'sourceSHA256': sha(SOURCE), 'sourceSize': list(source.size),
             'sourceAlphaBounds': bbox, 'retainedEveryNontransparentSourcePixelBeforeResize': True,
             'sourceClip': 'soldier.ranger.attack_front_01', 'sourceSeconds': .3,
             'yawDegrees': 0, 'cameraElevationDegrees': 0,
             'sourceProvenance': str(SOURCE.parent / 'provenance.json'),
             'attachmentAudit': str(ROOT / 'output/ranger-recruitment-portrait-v2/README.md'),
             'sourceWasActual3DBlenderRender': True, 'aiGeneratedArtwork': False,
             'bodyResize': list(body_size), 'transparentPadding': pad,
             'output': str(TARGET), 'outputSHA256': sha(TARGET), 'outputSize': list(finished.size),
             'hoverOutput': str(HOVER_TARGET), 'hoverOutputSHA256': sha(HOVER_TARGET),
             'hoverOutputSize': list(hovered.size),
             'hoverTreatment': {'reference': 'native UI-Buttons O016/O017 swordsman Sprite1/Sprite2',
                                'referenceMeanLumaIncreasePercent': 19,
                                'bodyRgbMultiplier': 1.19, 'outlineUnchanged': True,
                                'sameSilhouetteAndAlphaAsNormal': True,
                                'normalSolidBodyMeanLuma': round(opaque_mean_luma(canvas), 2),
                                'hoverSolidBodyMeanLuma': round(opaque_mean_luma(hover_body), 2)},
             'outline': {'radiusSourcePixels': 4 / 3, 'antialiasScale': 3, 'rgb': [30, 27, 19], 'opacity': .72,
                         'method': 'single antialiased alpha dilation behind body'},
             'opaqueBodyPixelsUnchangedAfterOutline': True, 'outlineNeverReducesBodyAlpha': True,
             'fullBootsHandsBowSwordRetained': True, 'groundShadowAdded': False,
             'worldEditorAndDetailIconsChanged': False, 'installedByThisScript': False,
             'limitation': 'Native-sized edge treatment is a measured-scale approximation, not recovered native source authoring settings.'}
    (OUT / 'provenance.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
    review = Image.new('RGB', (660, 442), '#b5af9c')
    d = ImageDraw.Draw(review)
    def f(size): return ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', size)
    d.text((12, 8), 'Level-camera Barracks icon — actual 3D render; deterministic outline', font=f(17), fill='#25251c')
    sources = [('Native Archer', ROOT / 'output/ui-capacity-review/assets/archer.png'),
               ('Native Swordsman', ROOT / 'output/ui-capacity-review/assets/swordsman.png'),
               ('Ranger full body', TARGET)]
    for i, (name, path) in enumerate(sources):
        icon = Image.open(path).convert('RGBA')
        x = 12 + i * 216
        d.text((x, 38), name, font=f(16), fill='#25251c')
        review.paste(icon, (x + (160 - icon.width) // 2, 66), icon)
        # The Barracks row uses a shared native scale and a 30x53 Ranger box.
        native_sizes = {'Native Archer': (106, 239), 'Native Swordsman': (107, 201)}
        if name in native_sizes:
            width, height = native_sizes[name]
            fit_size = (round(width * 68 / 133), round(height * 68 / 133))
        else:
            ratio = min(60 / icon.width, 106 / icon.height)
            fit_size = tuple(max(1, round(v * ratio)) for v in icon.size)
        fit = icon.resize(fit_size, Image.Resampling.LANCZOS)
        review.paste(fit, (x + 170 - fit.width // 2, 70 + 164 - fit.height), fit)
        d.text((x, 322), str(icon.size) + ' RGBA', font=f(14), fill='#25251c')
    d.text((12, 365), 'Large: source images. Small: one native scale, aligned feet; Ranger 30×53.', font=f(16), fill='#25251c')
    d.text((12, 393), 'No lower-leg crop; both boots, sword, bow and hands remain. Offline review.', font=f(15), fill='#25251c')
    review.save(OUT / 'fullbody-outline-review.png')
    hover_review = Image.new('RGBA', (finished.width * 2 + 24, finished.height + 12), '#b5af9c')
    hover_review.alpha_composite(finished, (4, 6))
    hover_review.alpha_composite(hovered, (finished.width + 20, 6))
    hover_review.convert('RGB').save(OUT / 'fullbody-hover-review.png')
    print(json.dumps({'output': str(TARGET), 'hoverOutput': str(HOVER_TARGET),
                      'size': finished.size, 'sha256': sha(TARGET),
                      'hoverSHA256': sha(HOVER_TARGET), 'sourceBounds': bbox}))


if __name__ == '__main__':
    main()
