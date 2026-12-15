import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.isobuilder import build_iso
from tools import disc
from tools.disc import DiscError, verify

GOOD_CNF = b"BOOT2 = cdrom0:\\SLUS_215.98;1\r\nVER = 1.00\r\nVMODE = NTSC\r\n"


class DiscTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)

    def iso(self, files):
        path = self.tmp / "Disco de Teste.iso"
        path.write_bytes(build_iso(files))
        return path

    def test_expected_identity_is_the_supported_dump(self):
        self.assertEqual(disc.ELF_NAME, "SLUS_215.98")
        self.assertEqual(disc.EXPECTED_BOOT, "cdrom0:\\SLUS_215.98;1")
        self.assertEqual(disc.ELF_SHA1, "ad54eb85d167093ed3b765108735189b301eea64")

    def test_wrong_region_is_refused_naming_what_was_found(self):
        iso = self.iso({"SYSTEM.CNF": b"BOOT2 = cdrom0:\\SLES_123.45;1\r\nVER = 1.00\r\n"})
        with self.assertRaisesRegex(DiscError, "SLES_123.45"):
            verify(iso)

    def test_wrong_executable_hash_is_refused(self):
        iso = self.iso({"SYSTEM.CNF": GOOD_CNF, "SLUS_215.98": b"not the game"})
        with self.assertRaisesRegex(DiscError, "SHA-1"):
            verify(iso)

    def test_cnf_without_boot2_is_refused(self):
        iso = self.iso({"SYSTEM.CNF": b"BOOT = cdrom:\\SLUS_000.01;1\r\n"})
        with self.assertRaisesRegex(DiscError, "BOOT2"):
            verify(iso)

    def test_disc_without_system_cnf_is_refused(self):
        iso = self.iso({"OTHER.BIN": b"x"})
        with self.assertRaisesRegex(DiscError, "SYSTEM.CNF"):
            verify(iso)

    def test_accepts_matching_disc(self):
        with mock.patch.object(disc, "ELF_SHA1", hashlib.sha1(b"elf").hexdigest()):
            verify(self.iso({"SYSTEM.CNF": GOOD_CNF, "SLUS_215.98": b"elf"}))

    def test_accepts_boot_line_without_spaces_and_in_lowercase(self):
        cnf = b"boot2=cdrom0:\\slus_215.98;1\n"
        with mock.patch.object(disc, "ELF_SHA1", hashlib.sha1(b"elf").hexdigest()):
            verify(self.iso({"SYSTEM.CNF": cnf, "SLUS_215.98": b"elf"}))


if __name__ == "__main__":
    unittest.main()
