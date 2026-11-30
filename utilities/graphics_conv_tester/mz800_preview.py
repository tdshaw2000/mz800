"""Preview how an image would look on a Sharp MZ-800 (320x200, 16 colours).

Exploration tool only: no Z80 code, tape output or plane data.

Setup (once):
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

Usage:
    python mz800_preview.py input.jpg -o preview.png [options]

Options:
    --fit {crop,stretch,letterbox}   how to reach 320x200 (default letterbox)
    --dither {none,fs,atkinson,bayer4,bayer8}   (default fs)
    --rgb                            plain RGB distance instead of Lab
    --brightness F --contrast F --saturation F   1.0 = unchanged
    --sharpen F                      0 = unchanged, e.g. 1.0 = noticeably sharper
    --scale N                        nearest-neighbour upscale (default 3)
    --serpentine                     alternate fs scan direction each row
    --compare                        side-by-side: original (resized) | converted
    --all-dithers DIR                write <stem>_<method>.png per method into DIR

Examples:
    python mz800_preview.py photo.jpg -o out.png --dither atkinson --contrast 1.2
    python mz800_preview.py photo.jpg --all-dithers dithers/ --compare
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

# ---------------------------------------------------------------------------
# Palette. Swap values here and nothing else needs to change.
# Source: mz800emu (github.com/michalhucik/mz800emu), src/emulator/display.c,
# array g_display_predef_colors. Index = MZ-800 colour code. These are the
# emulator's rendering of the analogue output, not a measured CRT reference.
# ---------------------------------------------------------------------------
PALETTE = [
    (0x00, 0x00, 0x00), (0x40, 0x40, 0xAC), (0xD0, 0x34, 0x00), (0xB4, 0x0C, 0x8C),
    (0x40, 0x6C, 0x00), (0x24, 0xCC, 0xFF), (0xE8, 0xD4, 0x30), (0xD0, 0xD0, 0xD0),
    (0x84, 0x84, 0x84), (0x00, 0x8C, 0xE8), (0xFF, 0x00, 0x00), (0xF0, 0x54, 0xCC),
    (0x54, 0xFF, 0x54), (0x80, 0xFF, 0xFF), (0xFF, 0xFF, 0x28), (0xFF, 0xFF, 0xFF),
]

SCREEN_WIDTH = 320
SCREEN_HEIGHT = 200
SCREEN_SIZE = (SCREEN_WIDTH, SCREEN_HEIGHT)
DEFAULT_SCALE = 3
CHANNEL_MAX = 255.0
BLACK = (0, 0, 0)

DITHER_METHODS = ["none", "fs", "atkinson", "bayer4", "bayer8"]
DEFAULT_DITHER = "fs"
FIT_MODES = ["crop", "stretch", "letterbox"]
DEFAULT_FIT = "letterbox"

# Ordered-dither amplitude in 0-255 RGB units; roughly the palette's step size.
BAYER_SPREAD = 80.0

# Error-diffusion kernels: (dx, dy, weight), weights as fractions of the error.
FLOYD_STEINBERG_KERNEL = [
    (1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16),
]
ATKINSON_KERNEL = [
    (1, 0, 1 / 8), (2, 0, 1 / 8), (-1, 1, 1 / 8), (0, 1, 1 / 8), (1, 1, 1 / 8), (0, 2, 1 / 8),
]
# Cap on the magnitude of the error pushed to neighbours, in each matching
# space's own units. Without it, colours the palette cannot reach leave a large
# residual that smears for many rows. Raise a value to approach uncapped diffusion.
MAX_DIFFUSED_ERROR_LAB = 20.0
MAX_DIFFUSED_ERROR_RGB = 64.0
KERNEL_REACH_X = 2
KERNEL_REACH_Y = 2

BAYER2 = np.array([[0, 2], [3, 1]])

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


def fit_image(image, fit_mode):
    if fit_mode == "stretch":
        return image.resize(SCREEN_SIZE, Image.LANCZOS)
    if fit_mode == "letterbox":
        contained = ImageOps.contain(image, SCREEN_SIZE, Image.LANCZOS)
        canvas = Image.new("RGB", SCREEN_SIZE, BLACK)
        offset = ((SCREEN_WIDTH - contained.width) // 2, (SCREEN_HEIGHT - contained.height) // 2)
        canvas.paste(contained, offset)
        return canvas
    return ImageOps.fit(image, SCREEN_SIZE, Image.LANCZOS)


def adjust_image(image, brightness=1.0, contrast=1.0, saturation=1.0, sharpen=0.0):
    image = ImageEnhance.Brightness(image).enhance(brightness)
    image = ImageEnhance.Contrast(image).enhance(contrast)
    image = ImageEnhance.Color(image).enhance(saturation)
    if sharpen:
        image = ImageEnhance.Sharpness(image).enhance(1.0 + sharpen)
    return image


def srgb_to_lab(rgb):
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


def to_matching_space(rgb, use_lab):
    return srgb_to_lab(rgb) if use_lab else np.asarray(rgb, dtype=np.float64)


def nearest_palette_indices(pixels, palette_space):
    distances = ((pixels[..., None, :] - palette_space) ** 2).sum(axis=-1)
    return distances.argmin(axis=-1)


def bayer_matrix(order):
    matrix = BAYER2
    while matrix.shape[0] < order:
        matrix = np.block([
            [4 * matrix, 4 * matrix + 2],
            [4 * matrix + 3, 4 * matrix + 1],
        ])
    return matrix


def quantise_ordered(rgb, order, palette_space, use_lab):
    matrix = bayer_matrix(order)
    thresholds = (matrix + 0.5) / matrix.size - 0.5
    height, width = rgb.shape[:2]
    tiled = np.tile(thresholds, (height // order + 1, width // order + 1))[:height, :width]
    shifted = np.clip(rgb + tiled[..., None] * BAYER_SPREAD, 0.0, CHANNEL_MAX)
    return nearest_palette_indices(to_matching_space(shifted, use_lab), palette_space)


def scan_columns(width, reverse):
    return range(width - 1, -1, -1) if reverse else range(width)


def quantise_diffused(rgb, kernel, palette_space, use_lab, serpentine=False):
    max_error = MAX_DIFFUSED_ERROR_LAB if use_lab else MAX_DIFFUSED_ERROR_RGB
    height, width = rgb.shape[:2]
    work = np.zeros((height + KERNEL_REACH_Y, width + 2 * KERNEL_REACH_X, 3))
    work[:height, KERNEL_REACH_X:KERNEL_REACH_X + width] = to_matching_space(rgb, use_lab)
    indices = np.zeros((height, width), dtype=np.int64)
    for y in range(height):
        reverse = serpentine and y % 2 == 1
        direction = -1 if reverse else 1
        for x in scan_columns(width, reverse):
            column = x + KERNEL_REACH_X
            pixel = work[y, column]
            choice = ((palette_space - pixel) ** 2).sum(axis=1).argmin()
            indices[y, x] = choice
            error = pixel - palette_space[choice]
            magnitude = np.sqrt(error @ error)
            if magnitude > max_error:
                error = error * (max_error / magnitude)
            for dx, dy, weight in kernel:
                work[y + dy, column + direction * dx] += error * weight
    return indices


def quantise(image, dither=DEFAULT_DITHER, use_lab=True, serpentine=False):
    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    palette_rgb = np.array(PALETTE, dtype=np.float64)
    palette_space = to_matching_space(palette_rgb, use_lab)
    if dither == "none":
        indices = nearest_palette_indices(to_matching_space(rgb, use_lab), palette_space)
    elif dither == "fs":
        indices = quantise_diffused(rgb, FLOYD_STEINBERG_KERNEL, palette_space, use_lab, serpentine)
    elif dither == "atkinson":
        indices = quantise_diffused(rgb, ATKINSON_KERNEL, palette_space, use_lab)
    elif dither in ("bayer4", "bayer8"):
        indices = quantise_ordered(rgb, int(dither[len("bayer"):]), palette_space, use_lab)
    else:
        raise ValueError(f"unknown dither method: {dither}")
    return Image.fromarray(np.array(PALETTE, dtype=np.uint8)[indices], "RGB")


def load_image(path):
    image = ImageOps.exif_transpose(Image.open(path))
    background = Image.new("RGBA", image.size, BLACK + (255,))
    return Image.alpha_composite(background, image.convert("RGBA")).convert("RGB")


def upscale(image, scale):
    return image.resize((image.width * scale, image.height * scale), Image.NEAREST)


def build_parser():
    parser = argparse.ArgumentParser(description="Preview an image as it would look on a Sharp MZ-800 (320x200, 16 colours).")
    parser.add_argument("input")
    parser.add_argument("-o", "--output")
    parser.add_argument("--fit", choices=FIT_MODES, default=DEFAULT_FIT)
    parser.add_argument("--dither", choices=DITHER_METHODS, default=DEFAULT_DITHER)
    parser.add_argument("--rgb", action="store_true", help="plain RGB distance instead of Lab")
    parser.add_argument("--brightness", type=float, default=1.0)
    parser.add_argument("--contrast", type=float, default=1.0)
    parser.add_argument("--saturation", type=float, default=1.0)
    parser.add_argument("--sharpen", type=float, default=0.0)
    parser.add_argument("--scale", type=int, default=DEFAULT_SCALE)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--serpentine", action="store_true",
                        help="alternate Floyd-Steinberg scan direction per row (fs only)")
    parser.add_argument("--all-dithers", metavar="DIR")
    return parser


def render(fitted, args, dither):
    adjusted = adjust_image(fitted, args.brightness, args.contrast, args.saturation, args.sharpen)
    converted = quantise(adjusted, dither=dither, use_lab=not args.rgb, serpentine=args.serpentine)
    if not args.compare:
        return upscale(converted, args.scale)
    side_by_side = Image.new("RGB", (SCREEN_WIDTH * 2, SCREEN_HEIGHT))
    side_by_side.paste(fitted, (0, 0))
    side_by_side.paste(converted, (SCREEN_WIDTH, 0))
    return upscale(side_by_side, args.scale)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.scale < 1:
        parser.error("--scale must be at least 1")
    if not args.output and not args.all_dithers:
        parser.error("one of -o/--output or --all-dithers is required")
    fitted = fit_image(load_image(args.input), args.fit)
    if args.all_dithers:
        folder = Path(args.all_dithers)
        folder.mkdir(parents=True, exist_ok=True)
        stem = Path(args.input).stem
        for method in DITHER_METHODS:
            render(fitted, args, method).save(folder / f"{stem}_{method}.png")
    if args.output:
        render(fitted, args, args.dither).save(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
