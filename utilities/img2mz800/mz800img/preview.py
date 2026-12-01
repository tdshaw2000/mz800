"""Preview helpers: nearest-neighbour upscale, side-by-side, monitor aspect."""

from PIL import Image

DEFAULT_SCALE = 3
SQUARE_PIXELS = 1.0


def upscale(image, scale):
    """Each pixel becomes a scale x scale block."""
    return image.resize((image.width * scale, image.height * scale), Image.NEAREST)


def side_by_side(left, right):
    combined = Image.new("RGB", (left.width + right.width, max(left.height, right.height)))
    combined.paste(left, (0, 0))
    combined.paste(right, (left.width, 0))
    return combined


def stretch_to_aspect(image, pixel_aspect):
    """Widen by pixel_aspect (pixel width / pixel height) to mimic a monitor's non-square pixels."""
    if pixel_aspect <= 0:
        raise ValueError(f"pixel aspect must be positive, got {pixel_aspect}")
    if pixel_aspect == SQUARE_PIXELS:
        return image.copy()
    return image.resize((int(image.width * pixel_aspect), image.height), Image.NEAREST)
