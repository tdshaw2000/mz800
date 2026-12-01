"""mz800img: convert an image to Sharp MZ-800 320x200 16-colour plane data.

    python -m mz800img photo.jpg -o photo.mzf --preview photo.png

See README.md for the options. Previews are decoded from the data actually
written (or, with --preview-only, from the same packed bytes in memory).
"""

import argparse
from pathlib import Path

from mz800img.adjustments import adjust_image
from mz800img.datafiles import read_image_body, write_image_data
from mz800img.fitting import DEFAULT_FIT, FIT_MODES, fit_image
from mz800img.imagefile import decode_image_body
from mz800img.loading import load_image
from mz800img.mzf import FIRST_PORTABLE_NAME_CHARACTER, LAST_PORTABLE_NAME_CHARACTER, NAME_LENGTH
from mz800img.palette import PALETTE, render_indices
from mz800img.planes import COLOUR_COUNT, pack_planes
from mz800img.preview import DEFAULT_SCALE, SQUARE_PIXELS, side_by_side, stretch_to_aspect, upscale
from mz800img.quantise import DEFAULT_DITHER, DITHER_METHODS, quantise

NAME_REPLACEMENT_CHARACTER = "-"
DEFAULT_LETTERBOX_INDEX = 0
MIN_SCALE = 1


def main(argv=None):
    parser = _build_parser()
    args = parser.parse_args(argv)
    _validate(parser, args)
    fitted = fit_image(load_image(args.input), args.fit, PALETTE[args.letterbox_colour])
    adjusted = adjust_image(fitted, args.brightness, args.contrast, args.saturation, args.sharpen)
    indices = quantise(adjusted, dither=args.dither, use_lab=args.lab)
    if args.preview_only:
        body = b"".join(pack_planes(indices))
    else:
        body = _write_data(args.output, indices, args.name or _name_from(args.input))
    _write_previews(args, fitted, render_indices(decode_image_body(body)))
    return 0


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="mz800img", description="Convert an image to Sharp MZ-800 320x200 16-colour plane data.")
    parser.add_argument("input", help="any image Pillow can read")
    parser.add_argument("-o", "--output", action="append", default=[], metavar="PATH",
                        help="data file; format from extension: .mzf, .bin (32000 bytes) or .pl0 (writes .pl0-.pl3). Repeatable")
    parser.add_argument("--name", help=f"MZF file name, up to {NAME_LENGTH} characters (default: from input file name)")
    parser.add_argument("--fit", choices=FIT_MODES, default=DEFAULT_FIT)
    parser.add_argument("--letterbox-colour", type=int, default=DEFAULT_LETTERBOX_INDEX, metavar="INDEX",
                        help=f"palette index 0-{COLOUR_COUNT - 1} for letterbox padding (default 0, black)")
    parser.add_argument("--dither", choices=DITHER_METHODS, default=DEFAULT_DITHER)
    parser.add_argument("--lab", action="store_true", help="match colours in Lab space instead of RGB")
    parser.add_argument("--brightness", type=float, default=1.0, help="1.0 = unchanged")
    parser.add_argument("--contrast", type=float, default=1.0, help="1.0 = unchanged")
    parser.add_argument("--saturation", type=float, default=1.0, help="1.0 = unchanged")
    parser.add_argument("--sharpen", type=float, default=0.0, help="0 = unchanged, 1.0 = noticeably sharper")
    parser.add_argument("--preview", metavar="PNG", help="write PNG at 320x200 and PNG_xN upscaled")
    parser.add_argument("--compare", metavar="PNG", help="write original | converted side by side, upscaled")
    parser.add_argument("--scale", type=int, default=DEFAULT_SCALE, help="nearest-neighbour upscale (default 3)")
    parser.add_argument("--aspect", type=float, default=SQUARE_PIXELS, metavar="RATIO",
                        help="pixel width/height applied to upscaled previews (default 1.0, square)")
    parser.add_argument("--preview-only", action="store_true", help="write previews only, no data files")
    return parser


def _validate(parser, args):
    if not args.preview_only and not args.output:
        parser.error("give at least one -o/--output, or use --preview-only")
    if args.preview_only and not (args.preview or args.compare):
        parser.error("--preview-only needs --preview or --compare")
    if not 0 <= args.letterbox_colour < COLOUR_COUNT:
        parser.error(f"--letterbox-colour must be 0-{COLOUR_COUNT - 1}")
    if args.scale < MIN_SCALE:
        parser.error(f"--scale must be at least {MIN_SCALE}")
    if args.aspect <= 0:
        parser.error("--aspect must be positive")


def _write_data(outputs, indices, name):
    """Write every requested data file; return the body read back from the first."""
    for output in outputs:
        for written in write_image_data(output, indices, name):
            print(f"wrote {written}")
    return read_image_body(outputs[0])


def _name_from(input_path):
    stem = Path(input_path).stem.upper()
    portable = "".join(
        character if FIRST_PORTABLE_NAME_CHARACTER <= ord(character) <= LAST_PORTABLE_NAME_CHARACTER
        else NAME_REPLACEMENT_CHARACTER
        for character in stem)
    return portable[:NAME_LENGTH]


def _write_previews(args, fitted, converted):
    if args.preview:
        preview = Path(args.preview)
        converted.save(preview)
        upscaled = preview.with_name(f"{preview.stem}_x{args.scale}{preview.suffix}")
        _for_viewing(converted, args).save(upscaled)
        print(f"wrote {preview}\nwrote {upscaled}")
    if args.compare:
        _for_viewing(side_by_side(fitted, converted), args).save(args.compare)
        print(f"wrote {args.compare}")


def _for_viewing(image, args):
    return stretch_to_aspect(upscale(image, args.scale), args.aspect)
