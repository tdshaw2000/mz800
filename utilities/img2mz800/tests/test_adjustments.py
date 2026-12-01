import numpy as np
from PIL import Image, ImageFilter

from mz800img.adjustments import adjust_image

WIDTH = 64
HEIGHT = 8
CHANNEL_MAX = 255
HALF = 0.5
DOUBLE = 2.0
MEAN_TOLERANCE = 2.0
ORANGE = (200, 120, 40)
DARK = (40, 40, 40)
LIGHT = (220, 220, 220)
SOFTEN_RADIUS = 2


def gradient():
    ramp = np.linspace(0, CHANNEL_MAX, WIDTH).astype(np.uint8)
    rgb = np.stack([np.tile(ramp, (HEIGHT, 1))] * 3, axis=-1)
    rgb[..., 0] = CHANNEL_MAX - rgb[..., 0]
    return Image.fromarray(rgb, "RGB")


def as_array(image):
    return np.asarray(image, dtype=np.float64)


def test_defaults_change_nothing():
    image = gradient()
    assert np.array_equal(as_array(adjust_image(image)), as_array(image))


def test_brightness_scales_values():
    image = Image.new("RGB", (WIDTH, HEIGHT), ORANGE)
    darker = as_array(adjust_image(image, brightness=HALF))
    assert abs(darker.mean() - as_array(image).mean() * HALF) < MEAN_TOLERANCE


def test_contrast_spreads_values():
    image = gradient()
    assert as_array(adjust_image(image, contrast=DOUBLE)).std() > as_array(image).std()


def test_zero_saturation_gives_grey():
    pixels = as_array(adjust_image(Image.new("RGB", (WIDTH, HEIGHT), ORANGE), saturation=0.0))
    assert (pixels[..., 0] == pixels[..., 1]).all() and (pixels[..., 1] == pixels[..., 2]).all()


def soft_edge():
    step = Image.new("RGB", (WIDTH, HEIGHT), DARK)
    step.paste(LIGHT, (WIDTH // 2, 0, WIDTH, HEIGHT))
    return step.filter(ImageFilter.GaussianBlur(SOFTEN_RADIUS))


def test_sharpen_changes_edges():
    image = soft_edge()
    assert not np.array_equal(as_array(adjust_image(image, sharpen=1.0)), as_array(adjust_image(image)))
