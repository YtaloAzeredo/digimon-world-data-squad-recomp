import contextlib
import io
import unittest
from unittest import mock

from tools.cli import COMMANDS, main
from tools.errors import DwdsError


class CliTest(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_no_command_prints_help_and_returns_2(self):
        code, out, err = self.run_main([])
        self.assertEqual(code, 2)
        self.assertIn("dwds", out + err)

    def test_unknown_command_returns_2(self):
        code, _, _ = self.run_main(["nope"])
        self.assertEqual(code, 2)

    def test_dwds_error_becomes_exit_1_without_traceback(self):
        def boom(args, paths):
            raise DwdsError("falhou de propósito")

        with mock.patch.dict(COMMANDS, {"boom": boom}):
            code, _, err = self.run_main(["boom"])
        self.assertEqual(code, 1)
        self.assertEqual(err.strip(), "dwds: falhou de propósito")

    def test_command_receives_project_paths_and_its_result_is_the_exit_code(self):
        seen = []

        def probe(args, paths):
            seen.append(paths)
            return 7

        with mock.patch.dict(COMMANDS, {"probe": probe}):
            code, _, _ = self.run_main(["probe"])
        self.assertEqual(code, 7)
        self.assertTrue((seen[0].root / "dwds").is_file())


if __name__ == "__main__":
    unittest.main()
