import numpy as np
import pytest

from mz800img.planes import (
    BYTES_PER_LINE,
    PLANE_COUNT,
    PLANE_SIZE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    pack_planes,
    unpack_planes,
)

COLOUR_COUNT = 16
RANDOM_SEED = 800


def blank_screen():
    return np.zeros((SCREEN_HEIGHT, SCREEN_WIDTH), dtype=np.uint8)


def test_produces_four_planes_of_8000_bytes():
    planes = pack_planes(blank_screen())
    assert len(planes) == PLANE_COUNT
    assert [len(plane) for plane in planes] == [PLANE_SIZE] * PLANE_COUNT


def test_leftmost_pixel_is_bit_zero_of_plane_one():
    screen = blank_screen()
    screen[0, 0] = 0b0001
    planes = pack_planes(screen)
    assert planes[0][0] == 0x01
    assert all(plane[0] == 0 for plane in planes[1:])


def test_eighth_pixel_is_bit_seven_and_index_bit_three_is_plane_four():
    screen = blank_screen()
    screen[0, 7] = 0b1000
    planes = pack_planes(screen)
    assert planes[3][0] == 0x80
    assert all(plane[0] == 0 for plane in planes[:3])


def test_byte_address_is_row_times_forty_plus_column_over_eight():
    screen = blank_screen()
    screen[1, 8] = 0b0010
    planes = pack_planes(screen)
    assert planes[1][BYTES_PER_LINE + 1] == 0x01
    assert sum(planes[1]) == 0x01


def test_round_trip_preserves_every_pixel():
    generator = np.random.default_rng(RANDOM_SEED)
    screen = generator.integers(0, COLOUR_COUNT, size=(SCREEN_HEIGHT, SCREEN_WIDTH), dtype=np.uint8)
    assert np.array_equal(unpack_planes(pack_planes(screen)), screen)


def test_rejects_wrong_screen_size():
    with pytest.raises(ValueError):
        pack_planes(np.zeros((SCREEN_HEIGHT, SCREEN_WIDTH - 1), dtype=np.uint8))


def test_rejects_index_above_fifteen():
    screen = blank_screen()
    screen[0, 0] = COLOUR_COUNT
    with pytest.raises(ValueError):
        pack_planes(screen)
