import colorsys
import hashlib

import numpy as np
import pytest
from PIL import Image

import mz800_preview as mz

PALETTE_SET = set(mz.PALETTE)
RED = (255, 0, 0)
WHITE = (255, 255, 255)
BETWEEN_PALETTE_GREYS = (170, 170, 170)
SOLID_SIZE = (50, 50)
# SHA-256 of quantise(gradient()) pixel bytes, captured before serpentine scanning existed.
RASTER_OUTPUT_DIGESTS = {
    "fs": "eddb2199d1fd8dcf1db6c236f232cd99c7158ad2e4356f17e3089186940b9e94",
    "atkinson": "13071f2c7592814841fecb514228b43226836169483366756f32c899b32a500e",
}


def solid(size, colour):
    return Image.new("RGB", size, colour)


def gradient(width=64, height=64):
    row = np.linspace(0, 255, width).astype(np.uint8)
    grey = np.tile(row, (height, 1))
    return Image.fromarray(np.stack([grey, grey[::-1], grey], axis=-1), "RGB")


def pixel_digest(image):
    return hashlib.sha256(np.asarray(image).tobytes()).hexdigest()


def pixel_colours(image):
    return set(map(tuple, np.asarray(image.convert("RGB")).reshape(-1, 3)))


# --- palette ---------------------------------------------------------------

def test_palette_has_sixteen_distinct_entries():
    assert len(mz.PALETTE) == 16
    assert len(set(mz.PALETTE)) == 16


def test_palette_matches_mz800emu_anchor_entries():
    assert mz.PALETTE[0] == (0x00, 0x00, 0x00)
    assert mz.PALETTE[7] == (0xD0, 0xD0, 0xD0)
    assert mz.PALETTE[15] == (0xFF, 0xFF, 0xFF)


# --- fit -------------------------------------------------------------------

@pytest.mark.parametrize("mode", mz.FIT_MODES)
@pytest.mark.parametrize("size", [(1000, 400), (300, 900), (320, 200)])
def test_fit_always_yields_screen_size(mode, size):
    assert mz.fit_image(solid(size, RED), mode).size == (320, 200)


def test_letterbox_pads_with_black_and_keeps_content():
    fitted = np.asarray(mz.fit_image(solid((100, 100), WHITE), "letterbox"))
    assert tuple(fitted[100, 160]) == WHITE
    assert tuple(fitted[100, 5]) == (0, 0, 0)
    assert tuple(fitted[100, 315]) == (0, 0, 0)


def test_crop_fills_whole_frame():
    fitted = np.asarray(mz.fit_image(solid((100, 100), WHITE), "crop"))
    assert (fitted == 255).all()


# --- quantise --------------------------------------------------------------

@pytest.mark.parametrize("dither", mz.DITHER_METHODS)
@pytest.mark.parametrize("use_lab", [True, False])
def test_output_only_contains_palette_colours(dither, use_lab):
    result = mz.quantise(gradient(), dither=dither, use_lab=use_lab)
    assert pixel_colours(result) <= PALETTE_SET


def test_none_dither_leaves_palette_image_unchanged():
    source = Image.new("RGB", (16, 1))
    source.putdata(mz.PALETTE)
    result = mz.quantise(source, dither="none")
    assert [tuple(pixel) for pixel in np.asarray(result)[0]] == mz.PALETTE


def test_lab_and_rgb_matching_disagree_on_some_colour():
    ramp = gradient()
    lab = np.asarray(mz.quantise(ramp, dither="none", use_lab=True))
    rgb = np.asarray(mz.quantise(ramp, dither="none", use_lab=False))
    assert (lab != rgb).any()


@pytest.mark.parametrize("dither", ["bayer4", "bayer8", "fs", "atkinson"])
def test_dithering_is_deterministic(dither):
    first = np.asarray(mz.quantise(gradient(), dither=dither))
    second = np.asarray(mz.quantise(gradient(), dither=dither))
    assert (first == second).all()


@pytest.mark.parametrize("dither", ["fs", "atkinson", "bayer4", "bayer8"])
def test_dither_mixes_colours_on_flat_mid_grey(dither):
    result = mz.quantise(solid(SOLID_SIZE, BETWEEN_PALETTE_GREYS), dither=dither)
    assert len(pixel_colours(result)) >= 2


def test_none_dither_gives_flat_result_on_flat_input():
    result = mz.quantise(solid(SOLID_SIZE, BETWEEN_PALETTE_GREYS), dither="none")
    assert len(pixel_colours(result)) == 1


def test_error_diffusion_does_not_bleed_far_into_black_below_saturated_rows():
    width, saturated_rows, black_rows, allowed_bleed_rows = 160, 40, 20, 5
    hues = [colorsys.hsv_to_rgb(column / width, 1.0, 1.0) for column in range(width)]
    sweep = (np.array(hues) * 255).astype(np.uint8)
    pixels = np.zeros((saturated_rows + black_rows, width, 3), dtype=np.uint8)
    pixels[:saturated_rows] = sweep
    result = np.asarray(mz.quantise(Image.fromarray(pixels, "RGB"), dither="fs"))
    settled = result[saturated_rows + allowed_bleed_rows:]
    assert (settled == 0).all()


@pytest.mark.parametrize("dither", sorted(RASTER_OUTPUT_DIGESTS))
def test_error_diffusion_output_matches_raster_baseline(dither):
    result = mz.quantise(gradient(), dither=dither)
    assert pixel_digest(result) == RASTER_OUTPUT_DIGESTS[dither]


# --- serpentine scanning --------------------------------------------------

SERPENTINE_ROW_WIDTH = 64


def asymmetric_row():
    """One row whose left and right halves differ, so scan direction matters."""
    return np.asarray(gradient(SERPENTINE_ROW_WIDTH, 1))


def stack_under_black_rows(row, black_row_count):
    black = np.zeros((black_row_count, row.shape[1], 3), dtype=np.uint8)
    return Image.fromarray(np.concatenate([black, row]), "RGB")


def quantise_single_row(row):
    return np.asarray(mz.quantise(Image.fromarray(row, "RGB"), dither="fs"))[0]


def test_serpentine_scans_odd_rows_right_to_left_with_mirrored_kernel():
    row = asymmetric_row()
    result = np.asarray(mz.quantise(stack_under_black_rows(row, 1), dither="fs", serpentine=True))
    expected = quantise_single_row(row[:, ::-1])[::-1]
    assert (result[1] == expected).all()


def test_serpentine_scans_even_rows_left_to_right():
    row = asymmetric_row()
    result = np.asarray(mz.quantise(stack_under_black_rows(row, 2), dither="fs", serpentine=True))
    assert (result[2] == quantise_single_row(row)).all()


@pytest.mark.parametrize("use_lab", [True, False])
def test_serpentine_output_only_contains_palette_colours(use_lab):
    result = mz.quantise(gradient(), dither="fs", use_lab=use_lab, serpentine=True)
    assert pixel_colours(result) <= PALETTE_SET


@pytest.mark.parametrize("dither", ["none", "atkinson", "bayer4", "bayer8"])
def test_serpentine_is_ignored_by_other_dithers(dither):
    with_flag = np.asarray(mz.quantise(gradient(), dither=dither, serpentine=True))
    without_flag = np.asarray(mz.quantise(gradient(), dither=dither))
    assert (with_flag == without_flag).all()


# --- adjustments -----------------------------------------------------------

def test_default_adjustments_leave_image_unchanged():
    source = gradient()
    result = mz.adjust_image(source)
    assert (np.asarray(result) == np.asarray(source)).all()


def test_zero_saturation_gives_grey():
    result = np.asarray(mz.adjust_image(solid(SOLID_SIZE, RED), saturation=0.0))
    assert (result[..., 0] == result[..., 1]).all()
    assert (result[..., 1] == result[..., 2]).all()


def test_zero_brightness_gives_black():
    result = np.asarray(mz.adjust_image(solid(SOLID_SIZE, WHITE), brightness=0.0))
    assert (result == 0).all()


# --- command line ----------------------------------------------------------

@pytest.fixture
def input_path(tmp_path):
    path = tmp_path / "in.png"
    gradient(200, 100).save(path)
    return path


def test_cli_writes_scaled_preview(tmp_path, input_path):
    output = tmp_path / "out.png"
    mz.main([str(input_path), "-o", str(output), "--scale", "3"])
    assert Image.open(output).size == (960, 600)


def test_cli_default_scale_is_three(tmp_path, input_path):
    output = tmp_path / "out.png"
    mz.main([str(input_path), "-o", str(output)])
    assert Image.open(output).size == (960, 600)


def test_cli_default_fit_letterboxes_instead_of_cropping(tmp_path):
    square_path = tmp_path / "square.png"
    solid((100, 100), WHITE).save(square_path)
    output = tmp_path / "out.png"
    mz.main([str(square_path), "-o", str(output), "--scale", "1"])
    pixels = np.asarray(Image.open(output))
    assert tuple(pixels[100, 160]) == WHITE
    assert tuple(pixels[100, 5]) == (0, 0, 0)
    assert tuple(pixels[100, 315]) == (0, 0, 0)


def test_cli_compare_doubles_width(tmp_path, input_path):
    output = tmp_path / "out.png"
    mz.main([str(input_path), "-o", str(output), "--scale", "1", "--compare"])
    assert Image.open(output).size == (640, 200)


def test_cli_all_dithers_writes_one_file_per_method(tmp_path, input_path):
    folder = tmp_path / "dithers"
    mz.main([str(input_path), "--all-dithers", str(folder), "--scale", "1"])
    assert len(list(folder.glob("*.png"))) == len(mz.DITHER_METHODS)


def test_cli_serpentine_changes_fs_output(tmp_path, input_path):
    raster, serpentine = tmp_path / "raster.png", tmp_path / "serpentine.png"
    mz.main([str(input_path), "-o", str(raster), "--scale", "1"])
    mz.main([str(input_path), "-o", str(serpentine), "--scale", "1", "--serpentine"])
    assert (np.asarray(Image.open(raster)) != np.asarray(Image.open(serpentine))).any()


def test_cli_rejects_unknown_dither(tmp_path, input_path):
    with pytest.raises(SystemExit) as raised:
        mz.main([str(input_path), "-o", str(tmp_path / "o.png"), "--dither", "bogus"])
    assert raised.value.code != 0
