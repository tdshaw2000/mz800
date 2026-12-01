"""Write and read the image data in each supported format, chosen by extension.

  .mzf  MZF tape file for the loader (header + 32000-byte body)
  .bin  the 32000-byte body alone: planes I-IV concatenated
  .pl0  four 8000-byte files .pl0-.pl3, plane I first
"""

from pathlib import Path

from mz800img.imagefile import build_image_mzf
from mz800img.mzf import HEADER_SIZE
from mz800img.planes import PLANE_COUNT, PLANE_SIZE, pack_planes

MZF_EXTENSION = ".mzf"
BIN_EXTENSION = ".bin"
PLANE_EXTENSION_PREFIX = ".pl"
FIRST_PLANE_EXTENSION = f"{PLANE_EXTENSION_PREFIX}0"
DATA_EXTENSIONS = (MZF_EXTENSION, BIN_EXTENSION, FIRST_PLANE_EXTENSION)
IMAGE_BODY_SIZE = PLANE_COUNT * PLANE_SIZE


def write_image_data(path, indices, name):
    """Write indices in the format named by path's extension; return the paths written."""
    path = Path(path)
    extension = _data_extension(path)
    if extension == MZF_EXTENSION:
        path.write_bytes(build_image_mzf(indices, name))
        return [path]
    planes = pack_planes(indices)
    if extension == BIN_EXTENSION:
        path.write_bytes(b"".join(planes))
        return [path]
    plane_paths = _plane_paths(path)
    for plane_path, data in zip(plane_paths, planes):
        plane_path.write_bytes(data)
    return plane_paths


def read_image_body(path):
    """Read back the 32000-byte body (planes I-IV) from any supported format."""
    path = Path(path)
    extension = _data_extension(path)
    if extension == MZF_EXTENSION:
        body = path.read_bytes()[HEADER_SIZE:]
    elif extension == BIN_EXTENSION:
        body = path.read_bytes()
    else:
        body = b"".join(plane_path.read_bytes() for plane_path in _plane_paths(path))
    if len(body) != IMAGE_BODY_SIZE:
        raise ValueError(f"{path}: image data is {len(body)} bytes, expected {IMAGE_BODY_SIZE}")
    return body


def _data_extension(path):
    extension = path.suffix.lower()
    if extension not in DATA_EXTENSIONS:
        raise ValueError(f"{path}: data file must end in one of {DATA_EXTENSIONS}")
    return extension


def _plane_paths(first_plane_path):
    return [first_plane_path.with_suffix(f"{PLANE_EXTENSION_PREFIX}{plane}") for plane in range(PLANE_COUNT)]
