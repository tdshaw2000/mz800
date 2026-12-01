import numpy as np
import pytest
from PIL import Image

from mz800img.cli import main
from mz800img.datafiles import read_image_body
from mz800img.imagefile import decode_image_body
from mz800img.mzf import HEADER_SIZE
from mz800img.palette import PALETTE, render_indices
from mz800img.planes import SCREEN_HEIGHT, SCREEN_WIDTH
from mz800img.testpattern import colour_bars

DEFAULT_SCALE = 3
OTHER_SCALE = 2
WIDER_PIXELS = 1.5
MID_GREY = (0x60, 0x60, 0x60)
GREY_INDEX = 8
GREEN_INDEX = 4
RED_INDEX = 2
BLACK_INDEX = 0
RGB_LAB_DISAGREEMENT = (0x90, 0x90, 0x40)
WHITE = (255, 255, 255)
SQUARE = 64
NAME_OFFSET = 1
NAME_LENGTH = 16


def flat_input(tmp_path, colour, name="input.png", size=(SCREEN_WIDTH, SCREEN_HEIGHT)):
    path = tmp_path / name
    Image.new("RGB", size, colour).save(path)
    return path


def converted(path):
    assert path.exists()
    return decode_image_body(read_image_body(path))


def test_writes_mzf_and_both_preview_sizes(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    mzf = tmp_path / "out.mzf"
    preview = tmp_path / "preview.png"
    assert main([str(source), "-o", str(mzf), "--preview", str(preview), "--dither", "none"]) == 0
    assert (converted(mzf) == GREY_INDEX).all()
    assert preview.exists()
    assert Image.open(preview).size == (SCREEN_WIDTH, SCREEN_HEIGHT)
    upscaled = tmp_path / f"preview_x{DEFAULT_SCALE}.png"
    assert upscaled.exists()
    assert Image.open(upscaled).size == (SCREEN_WIDTH * DEFAULT_SCALE, SCREEN_HEIGHT * DEFAULT_SCALE)


def test_preview_matches_decoded_data_file(tmp_path):
    source = tmp_path / "bars.png"
    render_indices(colour_bars()).save(source)
    data = tmp_path / "out.bin"
    preview = tmp_path / "preview.png"
    main([str(source), "-o", str(data), "--preview", str(preview), "--fit", "stretch"])
    assert preview.exists()
    assert np.array_equal(np.asarray(Image.open(preview)), np.asarray(render_indices(converted(data))))


def test_preview_only_writes_preview_but_no_data(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    data = tmp_path / "out.mzf"
    preview = tmp_path / "preview.png"
    assert main([str(source), "-o", str(data), "--preview", str(preview), "--preview-only", "--dither", "none"]) == 0
    assert preview.exists()
    assert not data.exists()


def test_compare_is_original_beside_converted_upscaled(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    compare = tmp_path / "compare.png"
    main([str(source), "--compare", str(compare), "--preview-only", "--dither", "none"])
    assert compare.exists()
    image = Image.open(compare)
    assert image.size == (2 * SCREEN_WIDTH * DEFAULT_SCALE, SCREEN_HEIGHT * DEFAULT_SCALE)
    assert image.getpixel((0, 0)) == MID_GREY
    assert image.getpixel((SCREEN_WIDTH * DEFAULT_SCALE, 0)) == PALETTE[GREY_INDEX]


def test_scale_and_aspect_shape_the_upscaled_preview(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    preview = tmp_path / "preview.png"
    main([str(source), "--preview", str(preview), "--preview-only", "--dither", "none",
          "--scale", str(OTHER_SCALE), "--aspect", str(WIDER_PIXELS)])
    upscaled = tmp_path / f"preview_x{OTHER_SCALE}.png"
    assert upscaled.exists()
    assert Image.open(upscaled).size == (int(SCREEN_WIDTH * OTHER_SCALE * WIDER_PIXELS), SCREEN_HEIGHT * OTHER_SCALE)
    assert Image.open(preview).size == (SCREEN_WIDTH, SCREEN_HEIGHT)


@pytest.mark.parametrize("dither", ["fs", "none"])
@pytest.mark.parametrize("lab", [False, True])
def test_colour_bars_survive_conversion_exactly(tmp_path, dither, lab):
    source = tmp_path / "bars.png"
    render_indices(colour_bars()).save(source)
    data = tmp_path / "bars.bin"
    main([str(source), "-o", str(data), "--fit", "stretch", "--dither", dither] + (["--lab"] if lab else []))
    assert np.array_equal(converted(data), colour_bars())


def test_mzf_name_defaults_to_sanitised_input_name(tmp_path):
    source = flat_input(tmp_path, MID_GREY, name="my_holiday photo 2026.png")
    mzf = tmp_path / "out.mzf"
    main([str(source), "-o", str(mzf), "--dither", "none"])
    assert mzf.exists()
    assert mzf.read_bytes()[NAME_OFFSET:NAME_OFFSET + NAME_LENGTH] == b"MY-HOLIDAY PHOTO"


def test_name_option_sets_mzf_name(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    mzf = tmp_path / "out.mzf"
    main([str(source), "-o", str(mzf), "--dither", "none", "--name", "SUNSET"])
    assert mzf.exists()
    assert mzf.read_bytes()[NAME_OFFSET:NAME_OFFSET + len("SUNSET")] == b"SUNSET"


def test_letterbox_colour_is_a_palette_index(tmp_path):
    source = flat_input(tmp_path, WHITE, size=(SQUARE, SQUARE))
    data = tmp_path / "out.bin"
    main([str(source), "-o", str(data), "--fit", "letterbox", "--letterbox-colour", str(RED_INDEX), "--dither", "none"])
    assert (converted(data)[:, 0] == RED_INDEX).all()


def test_letterbox_is_the_default_fit(tmp_path):
    source = flat_input(tmp_path, WHITE, size=(SQUARE, SQUARE))
    data = tmp_path / "out.bin"
    main([str(source), "-o", str(data), "--dither", "none"])
    indices = converted(data)
    assert (indices[:, 0] == BLACK_INDEX).all()
    assert (indices[:, SCREEN_WIDTH // 2] != BLACK_INDEX).all()


def test_adjustments_are_applied(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    data = tmp_path / "out.bin"
    main([str(source), "-o", str(data), "--brightness", "0", "--dither", "none"])
    assert (converted(data) == BLACK_INDEX).all()


def test_lab_option_switches_matching(tmp_path):
    source = flat_input(tmp_path, RGB_LAB_DISAGREEMENT)
    rgb, lab = tmp_path / "rgb.bin", tmp_path / "lab.bin"
    main([str(source), "-o", str(rgb), "--dither", "none"])
    main([str(source), "-o", str(lab), "--dither", "none", "--lab"])
    assert (converted(rgb) == GREY_INDEX).all()
    assert (converted(lab) == GREEN_INDEX).all()


def test_floyd_steinberg_is_the_default(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    data = tmp_path / "out.bin"
    main([str(source), "-o", str(data)])
    assert len(np.unique(converted(data))) > 1


def test_requires_output_unless_preview_only(tmp_path):
    source = flat_input(tmp_path, MID_GREY)
    with pytest.raises(SystemExit):
        main([str(source), "--preview", str(tmp_path / "p.png")])
