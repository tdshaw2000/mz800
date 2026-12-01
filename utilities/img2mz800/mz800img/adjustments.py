"""Optional pre-adjustments applied before quantising. Defaults change nothing."""

from PIL import ImageEnhance

UNCHANGED_FACTOR = 1.0


def adjust_image(image, brightness=1.0, contrast=1.0, saturation=1.0, sharpen=0.0):
    """Factors as Pillow ImageEnhance (1.0 = unchanged); sharpen 0 = none, 1 = noticeably sharper."""
    image = ImageEnhance.Brightness(image).enhance(brightness)
    image = ImageEnhance.Contrast(image).enhance(contrast)
    image = ImageEnhance.Color(image).enhance(saturation)
    if sharpen:
        image = ImageEnhance.Sharpness(image).enhance(UNCHANGED_FACTOR + sharpen)
    return image
