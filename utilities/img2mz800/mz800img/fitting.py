"""Bring an image to the MZ-800's 320x200: crop, stretch or letterbox."""

from PIL import Image, ImageOps

from mz800img.planes import SCREEN_HEIGHT, SCREEN_WIDTH

FIT_MODES = ("crop", "stretch", "letterbox")
DEFAULT_FIT = "letterbox"
BLACK = (0, 0, 0)
SCREEN_SIZE = (SCREEN_WIDTH, SCREEN_HEIGHT)
RESAMPLING = Image.LANCZOS


def fit_image(image, mode=DEFAULT_FIT, letterbox_colour=BLACK):
    """crop: fill and centre-crop; stretch: ignore aspect; letterbox: fit inside, pad with letterbox_colour."""
    if mode == "crop":
        return ImageOps.fit(image, SCREEN_SIZE, RESAMPLING)
    if mode == "stretch":
        return image.resize(SCREEN_SIZE, RESAMPLING)
    if mode == "letterbox":
        return _letterbox(image, letterbox_colour)
    raise ValueError(f"unknown fit mode {mode!r}; choose from {FIT_MODES}")


def _letterbox(image, colour):
    contained = ImageOps.contain(image, SCREEN_SIZE, RESAMPLING)
    canvas = Image.new("RGB", SCREEN_SIZE, colour)
    offset = ((SCREEN_WIDTH - contained.width) // 2, (SCREEN_HEIGHT - contained.height) // 2)
    canvas.paste(contained, offset)
    return canvas
