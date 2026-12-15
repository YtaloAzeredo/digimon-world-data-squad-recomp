import tempfile
import unittest
from pathlib import Path

from tests.isobuilder import build_iso
from tools.iso9660 import IsoError, read_file


class Iso9660Test(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)

    def write(self, data):
        path = self.tmp / "Disco de Teste.iso"
        path.write_bytes(data)
        return path

    def iso(self, files):
        return self.write(build_iso(files))

    def test_reads_small_file(self):
        self.assertEqual(read_file(self.iso({"SYSTEM.CNF": b"abc"}), "SYSTEM.CNF"), b"abc")

    def test_reads_file_spanning_sectors(self):
        data = bytes(range(256)) * 20
        self.assertEqual(read_file(self.iso({"BIG.BIN": data}), "BIG.BIN"), data)

    def test_reads_the_right_file_among_several(self):
        image = self.iso({"A.BIN": b"primeiro", "SYSTEM.CNF": b"segundo", "Z.BIN": b"terceiro"})
        self.assertEqual(read_file(image, "SYSTEM.CNF"), b"segundo")

    def test_reads_empty_file(self):
        self.assertEqual(read_file(self.iso({"EMPTY.BIN": b""}), "EMPTY.BIN"), b"")

    def test_name_is_case_insensitive_and_ignores_version(self):
        self.assertEqual(read_file(self.iso({"SLUS_215.98": b"x"}), "slus_215.98"), b"x")

    def test_finds_file_listed_in_second_directory_sector(self):
        files = {f"FILE{i:03d}.BIN": b"x" for i in range(90)}
        files["LAST.BIN"] = b"fim"
        self.assertEqual(read_file(self.iso(files), "LAST.BIN"), b"fim")

    def test_not_an_iso_raises(self):
        with self.assertRaisesRegex(IsoError, "ISO9660"):
            read_file(self.write(b"7z\xbc\xaf" + b"\0" * 70000), "SYSTEM.CNF")

    def test_file_shorter_than_descriptor_raises(self):
        with self.assertRaisesRegex(IsoError, "ISO9660"):
            read_file(self.write(b"\0" * 100), "SYSTEM.CNF")

    def test_missing_file_raises_with_name(self):
        with self.assertRaisesRegex(IsoError, "SYSTEM.CNF"):
            read_file(self.iso({"OTHER.BIN": b"x"}), "SYSTEM.CNF")

    def test_extent_past_end_of_image_raises(self):
        truncated = build_iso({"BIG.BIN": b"x" * 9000})[:-4096]
        with self.assertRaisesRegex(IsoError, "truncad"):
            read_file(self.write(truncated), "BIG.BIN")

    def test_directory_past_end_of_image_raises(self):
        truncated = build_iso({"A.BIN": b"x"})[: 17 * 2048]
        with self.assertRaisesRegex(IsoError, "truncad"):
            read_file(self.write(truncated), "A.BIN")


if __name__ == "__main__":
    unittest.main()
