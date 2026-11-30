"""Pack MZ-800 320x200x16 pixel indices into the four VRAM bitplanes and back.

Layout (mz800emu src/emulator/mzarch/mz800/gdg/mz800_framebuffer.c):
  - byte address = y * BYTES_PER_LINE + x // PIXELS_PER_BYTE
  - bit 0 of a byte is the LEFTMOST of its 8 pixels
  - bit n of a pixel's colour index lives in plane n (plane I = bit 0)
"""

import numpy as np

SCREEN_WIDTH = 320
SCREEN_HEIGHT = 200
PLANE_COUNT = 4
PIXELS_PER_BYTE = 8
BYTES_PER_LINE = SCREEN_WIDTH // PIXELS_PER_BYTE
PLANE_SIZE = BYTES_PER_LINE * SCREEN_HEIGHT
COLOUR_COUNT = 1 << PLANE_COUNT
SCREEN_SHAPE = (SCREEN_HEIGHT, SCREEN_WIDTH)
LEFTMOST_PIXEL_IN_BIT_ZERO = "little"


def pack_planes(indices):
    """Return PLANE_COUNT bytes objects of PLANE_SIZE, plane I first."""
    indices = np.asarray(indices)
    if indices.shape != SCREEN_SHAPE:
        raise ValueError(f"expected a {SCREEN_WIDTH}x{SCREEN_HEIGHT} screen, got shape {indices.shape}")
    if indices.min() < 0 or indices.max() >= COLOUR_COUNT:
        raise ValueError(f"colour indices must be 0-{COLOUR_COUNT - 1}")
    return [_pack_plane((indices >> plane) & 1) for plane in range(PLANE_COUNT)]


def _pack_plane(bits):
    return np.packbits(bits.astype(np.uint8), axis=1, bitorder=LEFTMOST_PIXEL_IN_BIT_ZERO).tobytes()


def unpack_planes(planes):
    """Inverse of pack_planes: PLANE_COUNT planes back to a screen of colour indices."""
    indices = np.zeros(SCREEN_SHAPE, dtype=np.uint8)
    for plane, data in enumerate(planes):
        indices |= _unpack_plane(data) << plane
    return indices


def _unpack_plane(data):
    packed = np.frombuffer(data, dtype=np.uint8).reshape(SCREEN_HEIGHT, BYTES_PER_LINE)
    return np.unpackbits(packed, axis=1, bitorder=LEFTMOST_PIXEL_IN_BIT_ZERO)
