"""Map an RGB image to MZ-800 colour indices: Floyd-Steinberg or no dither.

Ported from graphics_conv_tester/mz800_preview.py (fs and none only; standard
left-to-right scan). Matching is plain RGB distance unless use_lab is set.
"""

import numpy as np

from mz800img.palette import PALETTE

DITHER_METHODS = ("fs", "none")
DEFAULT_DITHER = "fs"
CHANNEL_MAX = 255.0

# (dx, dy, weight) as fractions of the quantisation error.
FLOYD_STEINBERG_KERNEL = [
    (1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16),
]
# Cap on the magnitude of the error pushed to neighbours, in each matching
# space's own units. Without it, colours the palette cannot reach leave a large
# residual that smears for many rows. This capped variant is the one judged
# best in graphics_conv_tester; raise a value to approach uncapped diffusion.
MAX_DIFFUSED_ERROR_RGB = 64.0
MAX_DIFFUSED_ERROR_LAB = 20.0
KERNEL_REACH = 1

# sRGB (D65) -> CIE XYZ -> Lab
SRGB_LINEAR_THRESHOLD = 0.04045
SRGB_LINEAR_DIVISOR = 12.92
SRGB_GAMMA_OFFSET = 0.055
SRGB_GAMMA_SCALE = 1.055
SRGB_GAMMA_EXPONENT = 2.4
SRGB_TO_XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
])
D65_WHITE = np.array([0.95047, 1.0, 1.08883])
LAB_EPSILON = 216 / 24389
LAB_KAPPA = 24389 / 27
LAB_L_SCALE = 116.0
LAB_L_OFFSET = 16.0
LAB_A_SCALE = 500.0
LAB_B_SCALE = 200.0


def quantise(image, dither=DEFAULT_DITHER, use_lab=False):
    """Return a height x width uint8 array of palette indices."""
    if dither not in DITHER_METHODS:
        raise ValueError(f"unknown dither method {dither!r}; choose from {DITHER_METHODS}")
    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    pixels = _to_matching_space(rgb, use_lab)
    palette = _to_matching_space(np.array(PALETTE, dtype=np.float64), use_lab)
    if dither == "none":
        return _squared_distances(pixels, palette).argmin(axis=-1).astype(np.uint8)
    max_error = MAX_DIFFUSED_ERROR_LAB if use_lab else MAX_DIFFUSED_ERROR_RGB
    return _floyd_steinberg(pixels, palette, max_error)


def _squared_distances(pixels, palette):
    """The one colour-distance function: squared Euclidean in the matching space."""
    return ((pixels[..., None, :] - palette) ** 2).sum(axis=-1)


def _floyd_steinberg(pixels, palette, max_error):
    height, width = pixels.shape[:2]
    work = np.zeros((height + KERNEL_REACH, width + 2 * KERNEL_REACH, pixels.shape[2]))
    work[:height, KERNEL_REACH:KERNEL_REACH + width] = pixels
    indices = np.zeros((height, width), dtype=np.uint8)
    for y in range(height):
        for x in range(width):
            column = x + KERNEL_REACH
            pixel = work[y, column]
            choice = _squared_distances(pixel, palette).argmin()
            indices[y, x] = choice
            error = _capped(pixel - palette[choice], max_error)
            for dx, dy, weight in FLOYD_STEINBERG_KERNEL:
                work[y + dy, column + dx] += error * weight
    return indices


def _capped(error, max_error):
    magnitude = np.sqrt(error @ error)
    return error * (max_error / magnitude) if magnitude > max_error else error


def _to_matching_space(rgb, use_lab):
    return _srgb_to_lab(rgb) if use_lab else np.asarray(rgb, dtype=np.float64)


def _srgb_to_lab(rgb):
    normalised = np.asarray(rgb, dtype=np.float64) / CHANNEL_MAX
    linear = np.where(
        normalised <= SRGB_LINEAR_THRESHOLD,
        normalised / SRGB_LINEAR_DIVISOR,
        ((normalised + SRGB_GAMMA_OFFSET) / SRGB_GAMMA_SCALE) ** SRGB_GAMMA_EXPONENT,
    )
    xyz_ratio = (linear @ SRGB_TO_XYZ.T) / D65_WHITE
    f = np.where(xyz_ratio > LAB_EPSILON, np.cbrt(xyz_ratio), (LAB_KAPPA * xyz_ratio + LAB_L_OFFSET) / LAB_L_SCALE)
    lightness = LAB_L_SCALE * f[..., 1] - LAB_L_OFFSET
    a_axis = LAB_A_SCALE * (f[..., 0] - f[..., 1])
    b_axis = LAB_B_SCALE * (f[..., 1] - f[..., 2])
    return np.stack([lightness, a_axis, b_axis], axis=-1)
