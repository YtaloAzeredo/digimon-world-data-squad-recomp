import unittest

from tools.paths import Paths


class PathsTest(unittest.TestCase):
    def test_discover_finds_the_project_root(self):
        self.assertTrue((Paths.discover().root / "dwds").is_file())


if __name__ == "__main__":
    unittest.main()
