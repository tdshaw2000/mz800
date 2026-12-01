from PIL import Image

from mz800img.loading import load_image

WIDTH = 40
HEIGHT = 20
EXIF_ORIENTATION_TAG = 0x0112
ROTATE_90_CLOCKWISE = 6
HALF_TRANSPARENT_WHITE = (255, 255, 255, 128)
OPAQUE_RED = (255, 0, 0, 255)
COMPOSITE_TOLERANCE = 1


def test_transparency_is_composited_on_black(tmp_path):
    path = tmp_path / "alpha.png"
    image = Image.new("RGBA", (WIDTH, HEIGHT), HALF_TRANSPARENT_WHITE)
    image.putpixel((0, 0), OPAQUE_RED)
    image.save(path)
    loaded = load_image(path)
    assert loaded.mode == "RGB"
    assert loaded.getpixel((0, 0)) == OPAQUE_RED[:3]
    assert all(abs(channel - 128) <= COMPOSITE_TOLERANCE for channel in loaded.getpixel((1, 1)))


def test_exif_orientation_is_applied(tmp_path):
    path = tmp_path / "rotated.jpg"
    exif = Image.Exif()
    exif[EXIF_ORIENTATION_TAG] = ROTATE_90_CLOCKWISE
    Image.new("RGB", (WIDTH, HEIGHT)).save(path, exif=exif)
    assert load_image(path).size == (HEIGHT, WIDTH)
