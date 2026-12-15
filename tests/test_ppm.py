import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from tools.errors import DwdsError
from tools.ppm import ppm_to_png

PIXELS = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])


def chunks(png):
    offset = 8
    while offset < len(png):
        (length,) = struct.unpack(">I", png[offset : offset + 4])
        kind = png[offset + 4 : offset + 8]
        data = png[offset + 8 : offset + 8 + length]
        (crc,) = struct.unpack(">I", png[offset + 8 + length : offset + 12 + length])
        yield kind, data, crc
        offset += 12 + length


class PpmTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.src = Path(holder.name) / "frame_00300.ppm"
        self.dst = Path(holder.name) / "png" / "frame_00300.png"

    def decode_idat(self, png):
        return zlib.decompress(b"".join(data for kind, data, _ in chunks(png) if kind == b"IDAT"))

    def test_converts_2x2_image(self):
        self.src.write_bytes(b"P6\n2 2\n255\n" + PIXELS)
        ppm_to_png(self.src, self.dst)
        png = self.dst.read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (2, 2))
        self.assertEqual(self.decode_idat(png), b"\x00" + PIXELS[:6] + b"\x00" + PIXELS[6:])

    def test_header_says_8_bit_rgb(self):
        self.src.write_bytes(b"P6\n2 2\n255\n" + PIXELS)
        ppm_to_png(self.src, self.dst)
        kind, data, _ = next(chunks(self.dst.read_bytes()))
        self.assertEqual(kind, b"IHDR")
        self.assertEqual(data[8:], bytes([8, 2, 0, 0, 0]))

    def test_every_chunk_has_a_valid_checksum_and_the_file_ends_with_iend(self):
        self.src.write_bytes(b"P6\n2 2\n255\n" + PIXELS)
        ppm_to_png(self.src, self.dst)
        found = list(chunks(self.dst.read_bytes()))
        for kind, data, crc in found:
            self.assertEqual(zlib.crc32(kind + data), crc)
        self.assertEqual([kind for kind, _, _ in found], [b"IHDR", b"IDAT", b"IEND"])

    def test_header_with_comment_and_single_spaces_is_read(self):
        self.src.write_bytes(b"P6 # feito pelo teste\n2 2 255\n" + PIXELS)
        ppm_to_png(self.src, self.dst)
        self.assertEqual(self.decode_idat(self.dst.read_bytes())[1:7], PIXELS[:6])

    def test_rejects_non_p6(self):
        self.src.write_bytes(b"P3\n1 1\n255\n0 0 0\n")
        with self.assertRaisesRegex(DwdsError, "frame_00300.ppm"):
            ppm_to_png(self.src, self.dst)

    def test_rejects_truncated_pixels(self):
        self.src.write_bytes(b"P6\n2 2\n255\n" + PIXELS[:5])
        with self.assertRaisesRegex(DwdsError, "frame_00300.ppm"):
            ppm_to_png(self.src, self.dst)

    def test_rejects_16_bit_samples(self):
        self.src.write_bytes(b"P6\n1 1\n65535\n" + bytes(6))
        with self.assertRaises(DwdsError):
            ppm_to_png(self.src, self.dst)


if __name__ == "__main__":
    unittest.main()
