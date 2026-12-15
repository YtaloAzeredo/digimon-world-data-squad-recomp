from __future__ import annotations

import struct

SECTOR = 2048
ROOT_LBA = 18


def both_endian_32(value: int) -> bytes:
    return struct.pack("<I", value) + struct.pack(">I", value)


def directory_record(name: bytes, lba: int, size: int, flags: int) -> bytes:
    record = bytearray(33)
    record[2:10] = both_endian_32(lba)
    record[10:18] = both_endian_32(size)
    record[25] = flags
    record[28:32] = b"\x01\x00\x00\x01"
    record[32] = len(name)
    record += name
    if len(record) % 2:
        record += b"\x00"
    record[0] = len(record)
    return bytes(record)


def pack_directory(records: list[bytes]) -> bytes:
    data = bytearray()
    for record in records:
        room = SECTOR - len(data) % SECTOR
        if len(record) > room:
            data += b"\x00" * room
        data += record
    data += b"\x00" * (-len(data) % SECTOR)
    return bytes(data)


def build_iso(files: dict[str, bytes]) -> bytes:
    names = list(files)
    placeholder = [directory_record(b"\x00", 0, 0, 2), directory_record(b"\x01", 0, 0, 2)]
    placeholder += [directory_record(f"{name};1".encode("ascii"), 0, 0, 0) for name in names]
    root_size = len(pack_directory(placeholder))
    lba = ROOT_LBA + root_size // SECTOR
    extents = {}
    for name in names:
        extents[name] = lba
        lba += max(1, -(-len(files[name]) // SECTOR))
    records = [
        directory_record(b"\x00", ROOT_LBA, root_size, 2),
        directory_record(b"\x01", ROOT_LBA, root_size, 2),
    ]
    for name in names:
        records.append(
            directory_record(f"{name};1".encode("ascii"), extents[name], len(files[name]), 0)
        )
    primary = bytearray(SECTOR)
    primary[0] = 1
    primary[1:6] = b"CD001"
    primary[6] = 1
    primary[156:190] = directory_record(b"\x00", ROOT_LBA, root_size, 2)
    terminator = bytearray(SECTOR)
    terminator[0] = 255
    terminator[1:6] = b"CD001"
    terminator[6] = 1
    image = bytearray(16 * SECTOR) + primary + terminator + pack_directory(records)
    for name in names:
        data = files[name]
        image += data + b"\x00" * (max(1, -(-len(data) // SECTOR)) * SECTOR - len(data))
    return bytes(image)
