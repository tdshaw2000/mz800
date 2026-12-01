"""The image data file the loader reads: planes I-IV concatenated, as an MZF."""

from mz800img.mzf import OBJECT_FILE_TYPE, build_mzf
from mz800img.planes import PLANE_COUNT, PLANE_SIZE, pack_planes, unpack_planes

# Must match BUFFER in loader/image_loader.asm; the loader forces this address anyway.
IMAGE_LOAD_ADDRESS = 0x2100
# If the data file is booted by mistake, jump to the monitor's reset vector.
MONITOR_RESET_ADDRESS = 0x0000


def build_image_mzf(indices, name):
    """MZF whose body is the four packed planes, plane I first."""
    body = b"".join(pack_planes(indices))
    return build_mzf(OBJECT_FILE_TYPE, name, IMAGE_LOAD_ADDRESS, MONITOR_RESET_ADDRESS, body)


def decode_image_body(body):
    """Inverse of the body written by build_image_mzf, back to colour indices."""
    planes = [body[plane * PLANE_SIZE:(plane + 1) * PLANE_SIZE] for plane in range(PLANE_COUNT)]
    return unpack_planes(planes)
