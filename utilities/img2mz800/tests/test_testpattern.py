import numpy as np
from PIL import Image

from mz800img.mzf import HEADER_SIZE
from mz800img.palette import PALETTE
from mz800img.planes import SCREEN_HEIGHT, SCREEN_WIDTH
from mz800img.testpattern import colour_bars, main

COLOUR_COUNT = 16
BAR_WIDTH = 20
IMAGE_BODY_SIZE = 32000


def test_bars_run_colour_zero_to_fifteen_left_to_right():
    bars = colour_bars()
    assert bars.shape == (SCREEN_HEIGHT, SCREEN_WIDTH)
    assert list(bars[0, ::BAR_WIDTH]) == list(range(COLOUR_COUNT))


def test_each_bar_is_twenty_pixels_wide():
    row = colour_bars()[0]
    for index in range(COLOUR_COUNT):
        assert np.count_nonzero(row == index) == BAR_WIDTH
        assert row[index * BAR_WIDTH + BAR_WIDTH - 1] == index


def test_every_row_is_identical():
    bars = colour_bars()
    assert (bars == bars[0]).all()


def test_cli_writes_mzf_and_reference_png_decoded_from_it(tmp_path):
    mzf_path = tmp_path / "bars.mzf"
    png_path = tmp_path / "bars.png"
    assert main(["-o", str(mzf_path), "--preview", str(png_path)]) == 0
    assert len(mzf_path.read_bytes()) == HEADER_SIZE + IMAGE_BODY_SIZE
    preview = Image.open(png_path)
    assert preview.size == (SCREEN_WIDTH, SCREEN_HEIGHT)
    assert preview.getpixel((0, 0)) == PALETTE[0]
    assert preview.getpixel((SCREEN_WIDTH - 1, SCREEN_HEIGHT - 1)) == PALETTE[COLOUR_COUNT - 1]
