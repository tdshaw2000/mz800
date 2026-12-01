import numpy as np

from mz800img.palette import PALETTE, render_indices

# mz800emu src/emulator/display.c lines 36-40, g_display_predef_colors.
MZ800EMU_COLOURS = [
    0x000000, 0x4040AC, 0xD03400, 0xB40C8C,
    0x406C00, 0x24CCFF, 0xE8D430, 0xD0D0D0,
    0x848484, 0x008CE8, 0xFF0000, 0xF054CC,
    0x54FF54, 0x80FFFF, 0xFFFF28, 0xFFFFFF,
]
COLOUR_COUNT = 16


def as_rgb(packed):
    return ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)


def test_palette_matches_mz800emu():
    assert PALETTE == [as_rgb(colour) for colour in MZ800EMU_COLOURS]


def test_render_maps_each_index_to_its_palette_colour():
    indices = np.arange(COLOUR_COUNT, dtype=np.uint8).reshape(2, COLOUR_COUNT // 2)
    image = render_indices(indices)
    assert image.size == (COLOUR_COUNT // 2, 2)
    assert image.mode == "RGB"
    for index in range(COLOUR_COUNT):
        row, column = divmod(index, COLOUR_COUNT // 2)
        assert image.getpixel((column, row)) == as_rgb(MZ800EMU_COLOURS[index])
