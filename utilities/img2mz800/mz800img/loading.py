"""Open any Pillow-readable image (PNG, JPEG, GIF, BMP, TIFF, WebP...) as upright RGB."""

from PIL import Image, ImageOps

BLACK_OPAQUE = (0, 0, 0, 255)


def load_image(path):
    """Apply EXIF orientation and composite any transparency onto black."""
    with Image.open(path) as opened:
        upright = ImageOps.exif_transpose(opened)
        background = Image.new("RGBA", upright.size, BLACK_OPAQUE)
        return Image.alpha_composite(background, upright.convert("RGBA")).convert("RGB")
