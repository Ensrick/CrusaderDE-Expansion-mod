"""Deterministic sprite-body color grading; never changes coverage or adds a contour.

The input is the straight-alpha Blender beauty pass, before the ground shadow.
Sharpening affects interior luminance only, with alpha-normalized blur so empty
canvas pixels cannot generate a dark border. Team masks remain separate data.
"""
import numpy as np
from PIL import Image, ImageFilter


def blur_scalar(values, radius):
    # Pillow's GaussianBlur operates on L rather than F images. Quantization is
    # smaller than one output byte and the sharpening threshold exceeds it.
    image = Image.fromarray(np.rint(np.clip(values, 0, 1) * 255).astype(np.uint8))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float64) / 255


def finish_body(image, *, midtone_gamma=1, saturation=1.1, sharp_amount=.8):
    pixels = np.asarray(image.convert('RGBA')).copy()
    rgb = pixels[:, :, :3].astype(np.float64) / 255
    alpha = pixels[:, :, 3].astype(np.float64) / 255
    luma = rgb @ np.array([.2126, .7152, .0722])

    # Lift shaded color without raising true black or changing white. Working
    # on luminance and retaining chroma avoids per-channel gamma desaturation.
    lifted = np.power(luma, midtone_gamma)
    toe = np.clip(luma / .08, 0, 1)
    toe = toe * toe * (3 - 2 * toe)
    lifted = luma + (lifted - luma) * toe
    chroma = (rgb - luma[:, :, None]) * (lifted / np.maximum(luma, 1e-6))[:, :, None]
    chroma *= saturation

    blurred_alpha = blur_scalar(alpha, .7)
    blurred_luma = blur_scalar(lifted * alpha, .7) / np.maximum(blurred_alpha, 1e-6)
    residual = lifted - blurred_luma
    residual = np.sign(residual) * np.maximum(np.abs(residual) - 2 / 255, 0)
    interior = np.asarray(image.getchannel('A').filter(ImageFilter.MinFilter(3))) >= 250
    detail = np.clip(residual * sharp_amount, -8 / 255, 8 / 255) * interior
    target = np.clip(lifted + detail, 0, 1)

    # Compress chroma only when needed to fit RGB gamut, rather than flattening
    # highlights by clipping individual channels. Preserve target luminance.
    capacity = np.where(chroma > 0, (1 - target[:, :, None]) / np.maximum(chroma, 1e-9),
                        target[:, :, None] / np.maximum(-chroma, 1e-9))
    fit = np.minimum(1, np.min(capacity, axis=2))
    result = target[:, :, None] + chroma * fit[:, :, None]
    pixels[:, :, :3] = np.rint(np.clip(result, 0, 1) * 255).astype(np.uint8)
    pixels[alpha == 0, :3] = 0
    return Image.fromarray(pixels)
