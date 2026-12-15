import tempfile
import unittest
from pathlib import Path

from tools.errors import DwdsError, require


class RequireTest(unittest.TestCase):
    def test_missing_path_raises_with_the_given_message(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(DwdsError, "dwds setup"):
            require(Path(tmp) / "nao-existe", "falta preparar: rode ./dwds setup")

    def test_existing_path_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            require(Path(tmp), "nunca aparece")


if __name__ == "__main__":
    unittest.main()
