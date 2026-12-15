from __future__ import annotations

import struct
import zlib
from pathlib import Path

from tools.errors import DwdsError

SIGNATURE = b"\x89PNG\r\n\x1a\n"
WHITESPACE = b" \t\r\n"


def read_token(data: bytes, offset: int) -> tuple[bytes, int]:
    while offset < len(data):
        if data[offset : offset + 1] == b"#":
            while offset < len(data) and data[offset : offset + 1] != b"\n":
                offset += 1
        elif data[offset : offset + 1] in WHITESPACE:
            offset += 1
        else:
            break
    start = offset
    while offset < len(data) and data[offset : offset + 1] not in WHITESPACE:
        offset += 1
    return data[start:offset], offset


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def ppm_to_png(src: Path, dst: Path) -> None:
    data = src.read_bytes()
    magic, offset = read_token(data, 0)
    fields = []
    for _ in range(3):
        token, offset = read_token(data, offset)
        fields.append(token)
    if magic != b"P6" or not all(field.isdigit() for field in fields) or int(fields[2]) != 255:
        raise DwdsError(f"{src.name} não é um quadro PPM binário (P6) de 8 bits")
    width, height = int(fields[0]), int(fields[1])
    stride = width * 3
    pixels = data[offset + 1 : offset + 1 + stride * height]
    if len(pixels) < stride * height:
        raise DwdsError(f"{src.name} está truncado: faltam pixels")
    rows = b"".join(b"\x00" + pixels[row * stride : (row + 1) * stride] for row in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        SIGNATURE
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(png)
