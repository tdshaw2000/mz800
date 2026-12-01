import numpy as np
import pytest
from PIL import Image

from mz800img.preview import side_by_side, stretch_to_aspect, upscale

WIDTH = 4
HEIGHT = 2
SCALE = 3
RED = (255, 0, 0)
BLUE = (0, 0, 255)
WIDER_PIXELS = 1.5
STRETCH_BASE_WIDTH = 320
STRETCH_BASE_HEIGHT = 200


def two_colour():
    image = Image.new("RGB", (WIDTH, HEIGHT), RED)
    image.putpixel((WIDTH - 1, HEIGHT - 1), BLUE)
    return image


def test_upscale_repeats_each_pixel_as_a_block():
    big = upscale(two_colour(), SCALE)
    assert big.size == (WIDTH * SCALE, HEIGHT * SCALE)
    corner = [big.getpixel((WIDTH * SCALE - 1 - dx, HEIGHT * SCALE - 1 - dy)) for dx in range(SCALE) for dy in range(SCALE)]
    assert corner == [BLUE] * (SCALE * SCALE)
    assert big.getpixel((WIDTH * SCALE - 1 - SCALE, HEIGHT * SCALE - 1)) == RED


def test_side_by_side_puts_left_then_right():
    left = Image.new("RGB", (WIDTH, HEIGHT), RED)
    right = Image.new("RGB", (WIDTH, HEIGHT), BLUE)
    combined = side_by_side(left, right)
    assert combined.size == (WIDTH * 2, HEIGHT)
    assert combined.getpixel((0, 0)) == RED
    assert combined.getpixel((WIDTH, 0)) == BLUE


def test_aspect_widens_by_pixel_ratio_and_keeps_height():
    image = Image.new("RGB", (STRETCH_BASE_WIDTH, STRETCH_BASE_HEIGHT))
    assert stretch_to_aspect(image, WIDER_PIXELS).size == (int(STRETCH_BASE_WIDTH * WIDER_PIXELS), STRETCH_BASE_HEIGHT)


def test_square_aspect_leaves_image_alone():
    image = two_colour()
    assert np.array_equal(np.asarray(stretch_to_aspect(image, 1.0)), np.asarray(image))


def test_rejects_non_positive_aspect():
    with pytest.raises(ValueError):
        stretch_to_aspect(two_colour(), 0.0)
