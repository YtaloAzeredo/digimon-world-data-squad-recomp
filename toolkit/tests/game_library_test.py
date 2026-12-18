import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOST, COMPLETE, INCOMPLETE = (Path(sys.argv.pop(1)).resolve() for _ in range(3))


class GameLibraryTest(unittest.TestCase):
    def run_host(self, library):
        env = {name: value for name, value in os.environ.items() if name != 'PS2_GAME_LIB'}
        if library is not None:
            env['PS2_GAME_LIB'] = str(library)
        return subprocess.run([str(HOST)], env=env, capture_output=True, text=True, check=False)

    def refused(self, library, reason):
        done = self.run_host(library)
        self.assertEqual(done.returncode, 3)
        self.assertEqual(done.stdout, '')
        self.assertTrue(done.stderr.startswith('[game] cannot load'), done.stderr)
        self.assertIn(reason, done.stderr)

    def test_code_comes_from_the_library(self):
        done = self.run_host(COMPLETE)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split(), ['code', 'vu', 'done'])

    def test_library_in_a_folder_with_spaces_and_accents(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / 'código do jogo' / 'a "b".dylib'
            library.parent.mkdir()
            library.write_bytes(COMPLETE.read_bytes())
            self.assertEqual(self.run_host(library).returncode, 0)

    def test_without_a_library_nothing_runs(self):
        self.refused(None, 'PS2_GAME_LIB')
        self.refused('', 'PS2_GAME_LIB')
        self.refused('/nowhere/game.dylib', '/nowhere/game.dylib')

    def test_damaged_library_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / 'game.dylib'
            for content in (b'', b'not a library', COMPLETE.read_bytes()[:200]):
                with self.subTest(size=len(content)):
                    library.write_bytes(content)
                    self.refused(library, 'game.dylib')

    def test_library_without_one_of_the_functions_is_refused_before_any_runs(self):
        self.refused(INCOMPLETE, 'register_generated_vu')


if __name__ == '__main__':
    unittest.main()
