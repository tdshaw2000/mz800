import numpy as np
import pytest

from mz800img.datafiles import read_image_body, write_image_data
from mz800img.imagefile import build_image_mzf
from mz800img.planes import PLANE_COUNT, SCREEN_HEIGHT, SCREEN_WIDTH, pack_planes

COLOUR_COUNT = 16
RANDOM_SEED = 800
NAME = "PHOTO"
IMAGE_BODY_SIZE = 32000


@pytest.fixture
def screen():
    generator = np.random.default_rng(RANDOM_SEED)
    return generator.integers(0, COLOUR_COUNT, size=(SCREEN_HEIGHT, SCREEN_WIDTH), dtype=np.uint8)


def test_mzf_extension_writes_image_mzf(tmp_path, screen):
    path = tmp_path / "photo.mzf"
    assert write_image_data(path, screen, NAME) == [path]
    assert path.read_bytes() == build_image_mzf(screen, NAME)
    assert read_image_body(path) == b"".join(pack_planes(screen))


def test_bin_extension_writes_32000_bytes_of_planes(tmp_path, screen):
    path = tmp_path / "photo.bin"
    assert write_image_data(path, screen, NAME) == [path]
    assert path.read_bytes() == b"".join(pack_planes(screen))
    assert read_image_body(path) == path.read_bytes()


def test_pl0_extension_writes_one_file_per_plane(tmp_path, screen):
    path = tmp_path / "photo.pl0"
    expected = [tmp_path / f"photo.pl{plane}" for plane in range(PLANE_COUNT)]
    assert write_image_data(path, screen, NAME) == expected
    for plane, data in enumerate(pack_planes(screen)):
        assert expected[plane].read_bytes() == data
    assert read_image_body(path) == b"".join(pack_planes(screen))


def test_rejects_unknown_extension(tmp_path, screen):
    with pytest.raises(ValueError):
        write_image_data(tmp_path / "photo.png", screen, NAME)
    with pytest.raises(ValueError):
        read_image_body(tmp_path / "photo.png")


def test_rejects_body_of_wrong_size(tmp_path):
    path = tmp_path / "short.bin"
    path.write_bytes(bytes(IMAGE_BODY_SIZE - 1))
    with pytest.raises(ValueError):
        read_image_body(path)
