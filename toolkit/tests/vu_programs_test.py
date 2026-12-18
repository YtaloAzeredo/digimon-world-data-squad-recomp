import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VURECOMP = Path(sys.argv.pop(1)).resolve()
MEMORY = 16384
NOP_LOWER = 0x8000033C
NOP_UPPER = 0x000002FF
END_BIT = 0x40000000


def instruction(number, end=False):
    move = 0x81E0033C | (number % 31 + 1) << 16 | 1 << 11
    return struct.pack('<II', move, NOP_UPPER | (END_BIT if end else 0))


def program(length, seed):
    body = b''.join(instruction(seed + i) for i in range(length - 2))
    return body + instruction(seed, end=True) + struct.pack('<II', NOP_LOWER, NOP_UPPER)


def key(memory, entry, length):
    value = 0xCBF29CE484222325 ^ entry
    for pc in range(entry, entry + length * 8, 8):
        for byte in struct.pack('<I', pc) + memory[pc:pc + 8]:
            value = (value ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return value


class VuProgramsTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name) / 'pasta com espaço'
        self.tmp.mkdir()
        self.first, self.second, self.third = program(40, 1), program(24, 9), program(16, 17)
        self.elf = self.tmp / 'game.elf'
        self.elf.write_bytes(b'\x7fELF' + b'\xAA' * 100 + self.first + b'\xBB' * 24 + self.second + b'\xCC' * 8 + self.third)
        one = self.first + bytes(64) + self.second
        two = self.first + bytes(640) + self.third
        self.recorded = self.tmp / 'vu1'
        self.recorded.mkdir()
        self.record(one, 0, 40)
        self.record(one, len(self.first) + 64, 24)
        self.record(two, len(self.first) + 640, 16)
        self.listing = self.tmp / 'programs.txt'

    def record(self, code, entry, length):
        memory = code.ljust(MEMORY, b'\0')
        name = f'{key(memory, entry, length):016X}_{entry:04X}.bin'
        (self.recorded / name).write_bytes(memory)

    def vurecomp(self, *arguments):
        return subprocess.run([str(VURECOMP), *map(str, arguments)], capture_output=True, text=True, check=False)

    def describe(self):
        done = self.vurecomp('--describe', self.elf, self.recorded, self.listing)
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.listing.read_text()

    def generated(self, name, *arguments):
        out = self.tmp / name
        done = self.vurecomp(*arguments, out)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('3 VU1 programs', done.stdout)
        return {file.name: file.read_bytes() for file in out.iterdir()}

    def test_listing_gives_the_same_code_as_the_recorded_programs(self):
        self.describe()
        listed = self.generated('listed', '--programs', self.listing, self.elf)
        self.assertEqual(listed, self.generated('recorded', self.recorded))
        self.assertIn('vu1_table.cpp', listed)

    def test_listing_holds_addresses_and_hashes_only(self):
        text = self.describe()
        self.assertEqual(text, self.describe())
        for line in text.splitlines():
            self.assertRegex(line, r'^(image( [0-9a-f]+:[0-9a-f]+:[0-9a-f]+)+|[0-9A-F]{16} [0-9a-f]{4})$')
        self.assertEqual(text.count('image '), 2)
        self.assertEqual(len(text.splitlines()), 5)

    def test_program_that_is_not_in_the_executable_cannot_be_described(self):
        self.record(program(20, 5), 0, 20)
        done = self.vurecomp('--describe', self.elf, self.recorded, self.listing)
        self.assertEqual(done.returncode, 1)
        self.assertIn('not in', done.stderr)
        self.assertFalse(self.listing.exists())

    def refused(self, text, elf=None):
        self.listing.write_text(text)
        out = self.tmp / 'refused'
        done = self.vurecomp('--programs', self.listing, elf or self.elf, out)
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertFalse(out.exists())
        return done.stderr

    def test_key_that_does_not_match_is_refused_with_the_line(self):
        lines = self.describe().splitlines()
        lines[1] = '0123456789ABCDEF' + lines[1][16:]
        self.assertIn('line 2: key mismatch', self.refused('\n'.join(lines) + '\n'))

    def test_executable_of_another_disc_is_refused(self):
        self.describe()
        other = self.tmp / 'other.elf'
        other.write_bytes(bytes(reversed(self.elf.read_bytes())))
        self.assertIn('line 2: key mismatch', self.refused(self.listing.read_text(), other))

    def test_piece_outside_the_memory_or_the_executable_is_refused(self):
        for piece in ('0:ffff00:100', '3fff:0:2', '0:0:fffffffffffffff8', 'ffffffff:0:8'):
            with self.subTest(piece=piece):
                self.assertIn('line 1: piece out of range', self.refused(f'image {piece}\n'))

    def test_lines_that_are_not_understood_are_refused(self):
        for text in ('hello\n', 'image\n', 'image 0:1\n', 'image 0:0:8x\n', '0123456789ABCDEF 0000\n', 'image 0:0:8\n12 zz\n'):
            with self.subTest(text=text):
                self.assertRegex(self.refused(text), r'line \d: not understood')

    def test_listing_without_programs_or_missing_files_are_refused(self):
        self.assertIn('no programs', self.refused(''))
        for arguments in (('--programs', self.tmp / 'missing', self.elf), ('--programs', self.elf, self.tmp / 'missing')):
            done = self.vurecomp(*arguments, self.tmp / 'out')
            self.assertEqual(done.returncode, 1)
            self.assertIn('cannot read', done.stderr)


if __name__ == '__main__':
    unittest.main()
