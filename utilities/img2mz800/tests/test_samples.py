"""Reference conversions: freeze the converter's output on a known input.

tests/samples/sweep.png is a synthetic 400x300 hue sweep (white at the top,
full colour in the middle, black at the bottom), so the default letterbox fit,
Floyd-Steinberg and colour matching all have work to do. The .bin files are
the expected 32000-byte plane data, produced by this converter and checked by
eye. If a deliberate change alters the output, review the new previews and
regenerate the expected files (README.md, "Reference samples").
"""

from pathlib import Path

import pytest

from mz800img.cli import main

SAMPLES = Path(__file__).parent / "samples"
SAMPLE_INPUT = SAMPLES / "sweep.png"


@pytest.mark.parametrize("expected_name, extra_options", [
    ("sweep-rgb.bin", []),
    ("sweep-lab.bin", ["--lab"]),
])
def test_sample_converts_to_reference_bytes(tmp_path, expected_name, extra_options):
    output = tmp_path / expected_name
    main([str(SAMPLE_INPUT), "-o", str(output), *extra_options])
    assert output.exists()
    assert output.read_bytes() == (SAMPLES / expected_name).read_bytes()
