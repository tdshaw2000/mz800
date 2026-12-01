import numpy as np
import pytest
from PIL import Image

from mz800img.fitting import fit_image
from mz800img.planes import SCREEN_HEIGHT, SCREEN_WIDTH

SQUARE = 100
GREY = (128, 128, 128)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)
WIDE_WIDTH = 800
WIDE_HEIGHT = 200
WIDE_EDGE = 100
RESAMPLE_TOLERANCE = 1
MIDDLE_ROW = SCREEN_HEIGHT // 2
CENTRE_COLUMN = SCREEN_WIDTH // 2


@pytest.mark.parametrize("mode", ["crop", "stretch", "letterbox"])
def test_every_mode_gives_screen_size(mode):
    fitted = fit_image(Image.new("RGB", (SQUARE, SQUARE), GREY), mode)
    assert fitted.size == (SCREEN_WIDTH, SCREEN_HEIGHT)
    assert fitted.mode == "RGB"


def test_crop_fills_screen_and_trims_the_overflowing_edges():
    wide = Image.new("RGB", (WIDE_WIDTH, WIDE_HEIGHT), GREY)
    wide.paste(GREEN, (0, 0, WIDE_EDGE, WIDE_HEIGHT))
    wide.paste(GREEN, (WIDE_WIDTH - WIDE_EDGE, 0, WIDE_WIDTH, WIDE_HEIGHT))
    pixels = np.asarray(fit_image(wide, "crop"), dtype=int)
    assert np.abs(pixels - GREY).max() <= RESAMPLE_TOLERANCE


def test_stretch_keeps_whole_image():
    halves = Image.new("RGB", (SQUARE, SQUARE), RED)
    halves.paste(BLUE, (SQUARE // 2, 0, SQUARE, SQUARE))
    fitted = fit_image(halves, "stretch")
    assert fitted.getpixel((0, MIDDLE_ROW)) == RED
    assert fitted.getpixel((SCREEN_WIDTH - 1, MIDDLE_ROW)) == BLUE


def test_letterbox_pads_sides_with_chosen_colour():
    fitted = fit_image(Image.new("RGB", (SQUARE, SQUARE), WHITE), "letterbox", letterbox_colour=RED)
    assert fitted.getpixel((0, MIDDLE_ROW)) == RED
    assert fitted.getpixel((SCREEN_WIDTH - 1, MIDDLE_ROW)) == RED
    assert fitted.getpixel((CENTRE_COLUMN, MIDDLE_ROW)) == WHITE
    assert fitted.getpixel((CENTRE_COLUMN, 0)) == WHITE


def test_rejects_unknown_mode():
    with pytest.raises(ValueError):
        fit_image(Image.new("RGB", (SQUARE, SQUARE)), "zoom")
