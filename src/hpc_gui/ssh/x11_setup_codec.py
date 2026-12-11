"""X11 connection-setup codec (byte order, lengths, padding).

No wx imports. Shared by the forwarder and tests only for parsing;
tests build incoming bytes by hand (struct) so builder bugs cannot cancel
out. The builder is used for the replacement packet sent to the real local
X server.
"""

from __future__ import annotations

_BIG_ENDIAN_MARK = 0x42  # b"B"
_LITTLE_ENDIAN_MARK = 0x6C  # b"l"
_MAX_AUTH_FIELD_BYTES = 256


def _pad4(length: int) -> int:
    return (-length) % 4


def parse_x11_setup(buffer: bytes) -> tuple[str, int, int, bytes, bytes, int]:
    """Parse one X11 connection-setup request.

    Returns ``(byte_order, major, minor, auth_name, auth_data, header_len)``
    where ``byte_order`` is ``"B"`` or ``"l"`` and ``header_len`` covers the
    12-byte prefix plus both padded auth fields. Raises ValueError on any
    malformed input.
    """
    if len(buffer) < 12:
        raise ValueError("x11 setup shorter than 12 bytes")
    mark = buffer[0]
    if mark == _BIG_ENDIAN_MARK:
        order, endian = "B", "big"
    elif mark == _LITTLE_ENDIAN_MARK:
        order, endian = "l", "little"
    else:
        raise ValueError(f"bad x11 byte order: {mark:#x}")
    major = int.from_bytes(buffer[2:4], endian)
    minor = int.from_bytes(buffer[4:6], endian)
    name_len = int.from_bytes(buffer[6:8], endian)
    data_len = int.from_bytes(buffer[8:10], endian)
    if name_len > _MAX_AUTH_FIELD_BYTES or data_len > _MAX_AUTH_FIELD_BYTES:
        raise ValueError("x11 auth field implausibly large")
    header_len = 12 + name_len + _pad4(name_len) + data_len + _pad4(data_len)
    if len(buffer) < header_len:
        raise ValueError("x11 setup truncated inside auth fields")
    name = bytes(buffer[12 : 12 + name_len])
    data_start = 12 + name_len + _pad4(name_len)
    data = bytes(buffer[data_start : data_start + data_len])
    return order, major, minor, name, data, header_len


def build_x11_setup(
    order: str,
    major: int,
    minor: int,
    auth_name: bytes,
    auth_data: bytes,
) -> bytes:
    """Build an X11 setup request with correct lengths and padding."""
    if order == "B":
        endian, mark = "big", _BIG_ENDIAN_MARK
    elif order == "l":
        endian, mark = "little", _LITTLE_ENDIAN_MARK
    else:
        raise ValueError(f"bad x11 byte order: {order!r}")
    if len(auth_name) > _MAX_AUTH_FIELD_BYTES or len(auth_data) > _MAX_AUTH_FIELD_BYTES:
        raise ValueError("x11 auth field too large")
    header = (
        bytes((mark, 0))
        + major.to_bytes(2, endian)
        + minor.to_bytes(2, endian)
        + len(auth_name).to_bytes(2, endian)
        + len(auth_data).to_bytes(2, endian)
        + bytes(2)
    )
    return (
        header
        + bytes(auth_name)
        + bytes(_pad4(len(auth_name)))
        + bytes(auth_data)
        + bytes(_pad4(len(auth_data)))
    )
