import numpy as np

from mz800img.imagefile import IMAGE_LOAD_ADDRESS, build_image_mzf, decode_image_body
from mz800img.mzf import HEADER_SIZE, OBJECT_FILE_TYPE
from mz800img.planes import PLANE_COUNT, PLANE_SIZE, SCREEN_HEIGHT, SCREEN_WIDTH, pack_planes

SIZE_OFFSET = 0x12
LOAD_ADDRESS_OFFSET = 0x14
EXEC_ADDRESS_OFFSET = 0x16
LOADER_BUFFER_ADDRESS = 0x2100
MONITOR_RESET_ADDRESS = 0x0000
IMAGE_BODY_SIZE = 32000
COLOUR_COUNT = 16
RANDOM_SEED = 800


def random_screen():
    generator = np.random.default_rng(RANDOM_SEED)
    return generator.integers(0, COLOUR_COUNT, size=(SCREEN_HEIGHT, SCREEN_WIDTH), dtype=np.uint8)


def word_at(data, offset):
    return int.from_bytes(data[offset:offset + 2], "little")


def test_body_is_planes_one_to_four_concatenated():
    screen = random_screen()
    data = build_image_mzf(screen, "TEST")
    assert len(data) == HEADER_SIZE + IMAGE_BODY_SIZE
    assert data[HEADER_SIZE:] == b"".join(pack_planes(screen))
    assert PLANE_COUNT * PLANE_SIZE == IMAGE_BODY_SIZE


def test_header_targets_loader_buffer_and_exec_is_monitor_reset():
    data = build_image_mzf(random_screen(), "TEST")
    assert data[:1] == bytes([OBJECT_FILE_TYPE])
    assert word_at(data, SIZE_OFFSET) == IMAGE_BODY_SIZE
    assert IMAGE_LOAD_ADDRESS == LOADER_BUFFER_ADDRESS
    assert word_at(data, LOAD_ADDRESS_OFFSET) == LOADER_BUFFER_ADDRESS
    assert word_at(data, EXEC_ADDRESS_OFFSET) == MONITOR_RESET_ADDRESS


def test_decoding_the_written_body_recovers_the_screen():
    screen = random_screen()
    body = build_image_mzf(screen, "TEST")[HEADER_SIZE:]
    assert np.array_equal(decode_image_body(body), screen)
