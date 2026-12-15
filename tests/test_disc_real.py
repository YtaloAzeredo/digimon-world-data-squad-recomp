import os
import unittest

from tools.disc import verify
from tools.env import resolve_iso
from tools.errors import DwdsError
from tools.paths import Paths


class RealDiscTest(unittest.TestCase):
    def test_configured_image_is_the_supported_dump(self):
        try:
            image = resolve_iso(None, os.environ, Paths.discover().env_file)
        except DwdsError as reason:
            self.skipTest(str(reason))
        verify(image)


if __name__ == "__main__":
    unittest.main()
