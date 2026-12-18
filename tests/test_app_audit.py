import bz2
import gzip
import lzma
import random
import struct
import tempfile
import unittest
from pathlib import Path

from tools.app_audit import audit

NOISE = random.Random(7)
GAME = b"\x7fELF\x01\x01\x01" + bytes(9) + b"\x02\x00\x08\x00" + NOISE.randbytes(20_000)


class AuditTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.package = Path(holder.name) / "pacote"
        self.elf = Path(holder.name) / "SLUS_215.98"
        self.elf.write_bytes(GAME)
        self.write(
            "App.app/Contents/MacOS/dwds-game", b"\xcf\xfa\xed\xfe" + NOISE.randbytes(50_000)
        )
        self.write("App.app/Contents/Resources/conversion/entries.txt", b"1c9420\n")
        self.write("LEIA-ME.txt", "é preciso ter o próprio disco".encode())

    def write(self, name, content):
        file = self.package / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        return file

    def found(self, name, content, reason):
        file = self.write(name, content)
        problems = audit(self.package, self.elf)
        file.unlink()
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(name, problems[0])
        self.assertIn(reason, problems[0])

    def test_clean_package_has_no_problems(self):
        self.assertEqual(audit(self.package, self.elf), [])
        self.assertEqual(audit(self.package, None), [])

    def test_executable_of_the_console_is_found_under_any_name(self):
        other = b"\x7fELF\x01\x01\x01" + bytes(9) + b"\x02\x00\x08\x00" + NOISE.randbytes(900)
        self.found("App.app/Contents/Resources/dados", other, "executável de PS2")

    def test_disc_image_is_found_under_any_name(self):
        image = bytes(16 * 2048) + b"\x01CD001\x01" + bytes(4096)
        self.found("App.app/Contents/Resources/dados", image, "imagem de disco")

    def test_generated_code_is_found_by_name(self):
        for name in (
            "unit_0000.cpp",
            "unit_005E.cpp.o",
            "vu1_000.cpp",
            "vu1_table.cpp",
            "table.cpp",
            "units.hpp",
        ):
            with self.subTest(name=name):
                self.found(f"App.app/Contents/Resources/{name}", b"x", "código convertido")

    def test_files_of_the_game_and_of_who_plays_are_found_by_name(self):
        for name in (
            "SLUS_215.98",
            "jogo.ISO",
            "dwds.ps2",
            "x.state",
            "AB_1270.bin",
            "libgame.dylib",
        ):
            with self.subTest(name=name):
                self.found(f"App.app/Contents/Resources/{name}", b"x", "não pode ir no pacote")

    def test_translated_code_inside_a_program_is_found(self):
        program = NOISE.randbytes(3000) + b"\0__ZN3gen11fn_001c9420ERN3ps23CpuE\0" + bytes(50)
        self.found("App.app/Contents/MacOS/outro", program, "código convertido")

    def test_translated_source_is_found_under_any_name(self):
        source = b'#include "units.hpp"\nnamespace gen {\nvoid fn_001c9420(Cpu &c) {}\n}\n'
        self.found("App.app/Contents/Resources/dados", source, "código convertido")

    def test_converter_that_writes_the_source_is_accepted(self):
        self.write(
            "App.app/Contents/Helpers/eerecomp", bytes(64) + b"namespace gen {\n\0" + bytes(64)
        )
        self.assertEqual(audit(self.package, self.elf), [])

    def test_compressed_files_are_refused_because_they_hide_what_they_carry(self):
        for pack in (gzip.compress, lzma.compress, bz2.compress):
            with self.subTest(pack=pack.__module__):
                self.found("App.app/Contents/Resources/dados", pack(GAME), "compactado")
        self.found("App.app/Contents/Resources/dados", b"PK\x03\x04" + bytes(40), "compactado")

    def test_names_that_only_look_like_translated_code_are_accepted(self):
        self.write("App.app/Contents/MacOS/outro", b"naga5front8type_gen8generate\0_ZN4gene3")
        self.assertEqual(audit(self.package, self.elf), [])

    def test_piece_of_the_game_executable_inside_any_file_is_found(self):
        for at, size, before in (
            (4096, 256, 1000),
            (8004, 192, 64),
            (12_000, 4000, 3),
            (5001, 200, 18),
        ):
            with self.subTest(at=at, size=size, before=before):
                content = NOISE.randbytes(before) + GAME[at : at + size] + NOISE.randbytes(700)
                self.found("App.app/Contents/MacOS/outro", content, "trecho do executável do jogo")

    def test_common_filling_is_not_mistaken_for_the_game(self):
        self.elf.write_bytes(GAME + bytes(5000) + b"\xff" * 5000 + b"\x01\x00\x00\x00" * 500)
        self.write("App.app/Contents/MacOS/outro", bytes(9000) + b"\xff" * 900 + b"\x01\0\0\0" * 99)
        self.assertEqual(audit(self.package, self.elf), [])

    def test_powers_of_ten_are_mathematics_and_not_the_game(self):
        table = struct.pack("<23d", *(10.0**power for power in range(23)))
        self.elf.write_bytes(GAME[: len(GAME) // 64 * 64] + table + GAME[:640])
        self.write("App.app/Contents/MacOS/outro", NOISE.randbytes(80) + table + bytes(9))
        self.assertEqual(audit(self.package, self.elf), [])
        other = struct.pack("<23d", *(3.7**power for power in range(23)))
        self.elf.write_bytes(GAME[: len(GAME) // 64 * 64] + other)
        self.write("App.app/Contents/MacOS/outro", NOISE.randbytes(80) + other)
        self.assertEqual(len(audit(self.package, self.elf)), 1)

    def test_local_folder_of_who_built_it_is_found(self):
        program = NOISE.randbytes(500) + b"\0/Users/alguem/projeto/src/x.c\0"
        self.write("App.app/Contents/MacOS/outro", program)
        problems = audit(self.package, self.elf, [Path("/Users/alguem")])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("App.app/Contents/MacOS/outro", problems[0])
        self.assertIn("caminho desta máquina", problems[0])
        self.assertEqual(audit(self.package, self.elf, [Path("/Users/outra")]), [])

    def test_links_that_leave_the_package_are_found_but_the_applications_one(self):
        (self.package / "Aplicativos").symlink_to("/Applications")
        self.assertEqual(audit(self.package, self.elf), [])
        (self.package / "fora").symlink_to("/tmp")
        self.assertIn("fora", audit(self.package, self.elf)[0])


if __name__ == "__main__":
    unittest.main()
