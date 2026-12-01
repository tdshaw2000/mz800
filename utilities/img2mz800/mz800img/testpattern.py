"""16 vertical colour bars, colour codes 0-15 left to right, for checking the loader.

    python -m mz800img.testpattern -o build/colourbars.mzf --preview build/colourbars.png

The preview is decoded from the MZF just written, not from the generated bars.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from mz800img.imagefile import build_image_mzf, decode_image_body
from mz800img.mzf import HEADER_SIZE
from mz800img.palette import render_indices
from mz800img.planes import COLOUR_COUNT, SCREEN_HEIGHT, SCREEN_WIDTH

BAR_WIDTH = SCREEN_WIDTH // COLOUR_COUNT
MZF_NAME = "COLOURBARS"


def colour_bars():
    row = (np.arange(SCREEN_WIDTH) // BAR_WIDTH).astype(np.uint8)
    return np.tile(row, (SCREEN_HEIGHT, 1))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the MZ-800 colour-bar test image as an MZF.")
    parser.add_argument("-o", "--output", required=True, help="MZF file to write")
    parser.add_argument("--preview", help="PNG decoded back from the written MZF")
    args = parser.parse_args(argv)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(build_image_mzf(colour_bars(), MZF_NAME))
    if args.preview:
        body = output.read_bytes()[HEADER_SIZE:]
        render_indices(decode_image_body(body)).save(args.preview)
    return 0


if __name__ == "__main__":
    sys.exit(main())
