import pytest

from mz800img.mzf import HEADER_SIZE, OBJECT_FILE_TYPE, build_mzf

TYPE_OFFSET = 0x00
NAME_OFFSET = 0x01
NAME_FIELD_LENGTH = 16
NAME_TERMINATOR_OFFSET = 0x11
SIZE_OFFSET = 0x12
LOAD_ADDRESS_OFFSET = 0x14
EXEC_ADDRESS_OFFSET = 0x16
COMMENT_OFFSET = 0x18
NAME_TERMINATOR = 0x0D
MAX_BODY_SIZE = 0xFFFF

LOAD_ADDRESS = 0x2100
EXEC_ADDRESS = 0x1234
BODY = bytes(range(10))


def build(name="BARS", body=BODY):
    return build_mzf(OBJECT_FILE_TYPE, name, LOAD_ADDRESS, EXEC_ADDRESS, body)


def word_at(data, offset):
    return int.from_bytes(data[offset:offset + 2], "little")


def test_body_follows_128_byte_header():
    data = build()
    assert len(data) == HEADER_SIZE + len(BODY)
    assert data[HEADER_SIZE:] == BODY


def test_type_byte():
    assert build()[TYPE_OFFSET] == OBJECT_FILE_TYPE


def test_name_is_padded_and_terminated_with_carriage_return():
    data = build(name="BARS")
    name_field = data[NAME_OFFSET:NAME_OFFSET + NAME_FIELD_LENGTH]
    assert name_field == b"BARS" + bytes([NAME_TERMINATOR]) * (NAME_FIELD_LENGTH - len("BARS"))
    assert data[NAME_TERMINATOR_OFFSET] == NAME_TERMINATOR


def test_sixteen_character_name_fills_field():
    name = "ABCDEFGHIJKLMNOP"
    data = build(name=name)
    assert data[NAME_OFFSET:NAME_OFFSET + NAME_FIELD_LENGTH] == name.encode("ascii")
    assert data[NAME_TERMINATOR_OFFSET] == NAME_TERMINATOR


def test_size_and_addresses_are_little_endian():
    data = build()
    assert word_at(data, SIZE_OFFSET) == len(BODY)
    assert word_at(data, LOAD_ADDRESS_OFFSET) == LOAD_ADDRESS
    assert word_at(data, EXEC_ADDRESS_OFFSET) == EXEC_ADDRESS
    assert data[SIZE_OFFSET:SIZE_OFFSET + 2] == bytes([len(BODY), 0])


def test_comment_area_is_zero():
    assert build()[COMMENT_OFFSET:HEADER_SIZE] == bytes(HEADER_SIZE - COMMENT_OFFSET)


def test_rejects_name_longer_than_sixteen():
    with pytest.raises(ValueError):
        build(name="A" * (NAME_FIELD_LENGTH + 1))


def test_rejects_lowercase_name():
    with pytest.raises(ValueError):
        build(name="bars")


def test_rejects_body_over_64k():
    with pytest.raises(ValueError):
        build(body=bytes(MAX_BODY_SIZE + 1))
