from __future__ import annotations

import hashlib
import re
from pathlib import Path

from tools.errors import DwdsError
from tools.iso9660 import IsoError, read_file

ELF_NAME = "SLUS_215.98"
EXPECTED_BOOT = "cdrom0:\\SLUS_215.98;1"
ELF_SHA1 = "ad54eb85d167093ed3b765108735189b301eea64"
GAME = "Digimon World Data Squad (NTSC-U)"

BOOT_LINE = re.compile(r"^\s*BOOT2\s*=\s*(\S+)", re.IGNORECASE | re.MULTILINE)


class DiscError(DwdsError):
    pass


def boot_program(cnf: bytes) -> str | None:
    match = BOOT_LINE.search(cnf.decode("ascii", "replace"))
    return match.group(1) if match else None


def verify(image: Path) -> None:
    try:
        cnf = read_file(image, "SYSTEM.CNF")
    except IsoError as reason:
        raise DiscError(str(reason)) from reason
    boot = boot_program(cnf)
    if boot is None:
        raise DiscError(f"o SYSTEM.CNF não indica o programa de boot (BOOT2): {image}")
    if boot.upper() != EXPECTED_BOOT.upper():
        raise DiscError(
            f"disco não suportado: o SYSTEM.CNF indica {boot}; "
            f"este projeto só aceita o {GAME}, que indica {EXPECTED_BOOT}"
        )
    try:
        digest = hashlib.sha1(read_file(image, ELF_NAME)).hexdigest()
    except IsoError as reason:
        raise DiscError(str(reason)) from reason
    if digest != ELF_SHA1:
        raise DiscError(
            f"o executável {ELF_NAME} é diferente do esperado: SHA-1 {digest}, "
            f"esperado {ELF_SHA1}; só o dump original do {GAME} é aceito"
        )
