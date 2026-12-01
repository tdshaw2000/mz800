import numpy as np
import pytest
from PIL import Image

from mz800img.palette import PALETTE
from mz800img.quantise import quantise

COLOUR_COUNT = 16
FLAT_INDEX = 5
FLAT_SIZE = (40, 30)
MID_GREY = (0x60, 0x60, 0x60)
GREY_INDEX = 8
GREEN_INDEX = 4
# Nearest palette entry is gray in RGB but green in Lab (checked against the palette).
RGB_LAB_DISAGREEMENT = (0x90, 0x90, 0x40)
MEAN_TOLERANCE = 8.0


def flat(colour, size=FLAT_SIZE):
    return Image.new("RGB", size, colour)


def palette_strip():
    strip = Image.new("RGB", (COLOUR_COUNT, 1))
    strip.putdata(PALETTE)
    return strip


@pytest.mark.parametrize("dither", ["fs", "none"])
@pytest.mark.parametrize("use_lab", [False, True])
def test_every_palette_colour_maps_to_its_own_index(dither, use_lab):
    indices = quantise(palette_strip(), dither=dither, use_lab=use_lab)
    assert indices.shape == (1, COLOUR_COUNT)
    assert indices.dtype == np.uint8
    assert list(indices[0]) == list(range(COLOUR_COUNT))


def test_flat_palette_colour_has_no_dither_noise():
    indices = quantise(flat(PALETTE[FLAT_INDEX]), dither="fs")
    assert (indices == FLAT_INDEX).all()


def test_no_dither_maps_mid_grey_to_single_nearest_colour():
    indices = quantise(flat(MID_GREY), dither="none")
    assert (indices == GREY_INDEX).all()


def test_floyd_steinberg_mixes_colours_to_preserve_mean_brightness():
    indices = quantise(flat(MID_GREY), dither="fs")
    assert len(np.unique(indices)) > 1
    rendered = np.array(PALETTE, dtype=np.float64)[indices]
    assert abs(rendered.mean() - MID_GREY[0]) < MEAN_TOLERANCE


def test_lab_matching_changes_nearest_colour():
    rgb = quantise(flat(RGB_LAB_DISAGREEMENT), dither="none", use_lab=False)
    lab = quantise(flat(RGB_LAB_DISAGREEMENT), dither="none", use_lab=True)
    assert (rgb == GREY_INDEX).all()
    assert (lab == GREEN_INDEX).all()


def test_rejects_unknown_dither():
    with pytest.raises(ValueError):
        quantise(flat(MID_GREY), dither="atkinson")
