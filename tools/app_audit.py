from __future__ import annotations

import os
import re
import struct
from collections.abc import Iterator, Sequence
from pathlib import Path

CHUNK = 64
DISTINCT_BYTES = 16
POWERS_OF_TEN = struct.pack("<23d", *(10.0**power for power in range(23)))
CONSOLE_PROGRAM = b"\x7fELF\x01\x01"
CONSOLE_MACHINE = b"\x08\x00"
DISC_MARK = (16 * 2048, b"\x01CD001")
TRANSLATED_SYMBOL = b"_ZN3gen"
TRANSLATED_SOURCE = b"namespace gen {"
COMPRESSED = (b"\x1f\x8b", b"PK\x03\x04", b"\xfd7zXZ\x00", b"BZh", b"\x28\xb5\x2f\xfd")
TRANSLATED_FILE = re.compile(
    r"(unit_[0-9A-Fa-f]+|vu1_[0-9A-Za-z]+|table|units)\.(cpp|hpp|o|cpp\.o)", re.IGNORECASE
)
FORBIDDEN_FILE = re.compile(
    r"sl[a-z]{2}_\d{3}\.\d{2}|.*\.(iso|ps2|state|bin|ppm)|libgame\.dylib", re.IGNORECASE
)
APPLICATIONS = Path("/Applications")


def chunks_of(elf: Path) -> dict[int, set[bytes]]:
    content = elf.read_bytes()
    found: dict[int, set[bytes]] = {}
    for start in range(0, len(content) - CHUNK + 1, CHUNK):
        chunk = content[start : start + CHUNK]
        if len(set(chunk)) >= DISTINCT_BYTES and chunk not in POWERS_OF_TEN:
            found.setdefault(int.from_bytes(chunk[:4], "little"), set()).add(chunk)
    return found


def has_chunk(content: bytes, chunks: dict[int, set[bytes]]) -> bool:
    for shift in range(4) if chunks else ():
        size = (len(content) - shift) // 4 * 4
        for index, word in enumerate(memoryview(content)[shift : shift + size].cast("I")):
            at = shift + index * 4
            if word in chunks and content[at : at + CHUNK] in chunks[word]:
                return True
    return False


def problem_of(file: Path, chunks: dict[int, set[bytes]], private: Sequence[Path]) -> str | None:
    if TRANSLATED_FILE.fullmatch(file.name):
        return "é código convertido do jogo"
    if FORBIDDEN_FILE.fullmatch(file.name):
        return "não pode ir no pacote"
    content = file.read_bytes()
    if content.startswith(CONSOLE_PROGRAM) and content[18:20] == CONSOLE_MACHINE:
        return "é um executável de PS2"
    at, mark = DISC_MARK
    if content[at : at + len(mark)] == mark:
        return "é uma imagem de disco"
    if content.startswith(COMPRESSED):
        return "está compactado, e não dá para conferir o que há dentro"
    is_text = b"\0" not in content
    if TRANSLATED_SYMBOL in content or (is_text and TRANSLATED_SOURCE in content):
        return "tem código convertido do jogo"
    if any(os.fsencode(folder) in content for folder in private):
        return "guarda um caminho desta máquina"
    if has_chunk(content, chunks):
        return "tem um trecho do executável do jogo"
    return None


def inside(link: Path, package: Path) -> bool:
    target = link.resolve()
    return target == APPLICATIONS or package.resolve() in target.parents


def problems_in(
    package: Path, chunks: dict[int, set[bytes]], private: Sequence[Path]
) -> Iterator[str]:
    for file in sorted(package.rglob("*")):
        name = file.relative_to(package).as_posix()
        if file.is_symlink():
            if not inside(file, package):
                yield f"{name} aponta para fora do pacote"
        elif file.is_file():
            problem = problem_of(file, chunks, private)
            if problem:
                yield f"{name} {problem}"


def audit(package: Path, elf: Path | None, private: Sequence[Path] = ()) -> list[str]:
    return list(problems_in(package, chunks_of(elf) if elf else {}, private))
