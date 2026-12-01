"""Build Sharp MZ tape files (MZF): a 128-byte header followed by the body.

Header layout (mz800emu src/libs/mzf/mzf.h, st_MZF_HEADER), 16-bit fields little-endian:
  00h type, 01h-10h name, 11h name terminator, 12h size, 14h load address,
  16h exec address, 18h-7Fh comment.
"""

HEADER_SIZE = 128
OBJECT_FILE_TYPE = 0x01
NAME_LENGTH = 16
NAME_TERMINATOR = 0x0D
COMMENT_LENGTH = 104
MAX_BODY_SIZE = 0xFFFF
WORD_SIZE = 2
WORD_BYTE_ORDER = "little"

# Range where Sharp MZ ASCII coincides with ASCII: space, punctuation, digits,
# upper-case letters, [ \ ]. Lower case is a different code page on the MZ.
FIRST_PORTABLE_NAME_CHARACTER = 0x20
LAST_PORTABLE_NAME_CHARACTER = 0x5D


def build_mzf(file_type, name, load_address, exec_address, body):
    """Return the complete MZF file: header then body."""
    if len(body) > MAX_BODY_SIZE:
        raise ValueError(f"body is {len(body)} bytes; an MZF holds at most {MAX_BODY_SIZE}")
    header = (
        bytes([file_type])
        + _encode_name(name)
        + _word(len(body))
        + _word(load_address)
        + _word(exec_address)
        + bytes(COMMENT_LENGTH)
    )
    return header + bytes(body)


def _encode_name(name):
    if len(name) > NAME_LENGTH:
        raise ValueError(f"MZF name {name!r} is longer than {NAME_LENGTH} characters")
    encoded = name.encode("ascii", errors="replace")
    if any(not FIRST_PORTABLE_NAME_CHARACTER <= code <= LAST_PORTABLE_NAME_CHARACTER for code in encoded):
        raise ValueError(f"MZF name {name!r} may only use space, digits, upper case and common punctuation")
    padding = bytes([NAME_TERMINATOR]) * (NAME_LENGTH - len(encoded))
    return encoded + padding + bytes([NAME_TERMINATOR])


def _word(value):
    return value.to_bytes(WORD_SIZE, WORD_BYTE_ORDER)
