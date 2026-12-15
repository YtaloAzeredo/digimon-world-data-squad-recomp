import unittest

from tools.paths import Paths
from tools.setup_cmd import check_pins


class RealPinsTest(unittest.TestCase):
    def test_reference_port_pins_the_same_toolkit_commit_as_we_do(self):
        paths = Paths.discover()
        if not paths.port_patch.parent.is_dir():
            self.skipTest("submódulos não inicializados: rode ./dwds setup")
        check_pins(paths)


if __name__ == "__main__":
    unittest.main()
