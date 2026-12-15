from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO

from tools.errors import DwdsError

SECTOR = 2048
PRIMARY_SECTOR = 16
ROOT_RECORD_OFFSET = 156
DIRECTORY_FLAG = 0x02


class IsoError(DwdsError):
    pass


def read_extent(handle: BinaryIO, image: Path, total: int, lba: int, size: int) -> bytes:
    start = lba * SECTOR
    if start + size > total:
        raise IsoError(f"imagem truncada ou corrompida: {image}")
    handle.seek(start)
    return handle.read(size)


def extent_of(record: bytes) -> tuple[int, int]:
    return struct.unpack_from("<I", record, 2)[0], struct.unpack_from("<I", record, 10)[0]


def plain_name(raw: bytes) -> str:
    return raw.decode("ascii", "replace").split(";")[0].upper()


def find_file(directory: bytes, name: str) -> tuple[int, int] | None:
    wanted = name.upper()
    offset = 0
    while offset < len(directory):
        length = directory[offset]
        if length == 0:
            offset = (offset // SECTOR + 1) * SECTOR
            continue
        record = directory[offset : offset + length]
        offset += length
        if len(record) < 34 or record[25] & DIRECTORY_FLAG:
            continue
        if plain_name(record[33 : 33 + record[32]]) == wanted:
            return extent_of(record)
    return None


def read_file(image: Path, name: str) -> bytes:
    total = image.stat().st_size
    with image.open("rb") as handle:
        handle.seek(PRIMARY_SECTOR * SECTOR)
        primary = handle.read(SECTOR)
        if len(primary) < SECTOR or primary[0] != 1 or primary[1:6] != b"CD001":
            raise IsoError(f"não é uma imagem ISO9660 de disco: {image}")
        root_lba, root_size = extent_of(primary[ROOT_RECORD_OFFSET : ROOT_RECORD_OFFSET + 34])
        directory = read_extent(handle, image, total, root_lba, root_size)
        found = find_file(directory, name)
        if found is None:
            raise IsoError(f"arquivo {name} não encontrado na raiz da imagem: {image}")
        return read_extent(handle, image, total, found[0], found[1])
