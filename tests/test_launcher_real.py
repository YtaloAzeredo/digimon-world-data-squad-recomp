import json
import subprocess
import unittest

from tools.launcher import SELF_TEST, launcher_argv, self_test, up_to_date
from tools.paths import Paths
from tools.settings import Settings

PATHS = Paths.discover()
BUILT = PATHS.launcher_source.is_file() and up_to_date(PATHS)
VALID = ["--res", "720", "--aspect", "16:9", "--volume", "80", "--fullscreen", "0"]
VALID += ["--title", "Nome de Teste", "--saves", "/jogos/save_data"]


@unittest.skipUnless(
    BUILT, "o launcher não está compilado ou está desatualizado: rode ./dwds build"
)
class RealLauncherTest(unittest.TestCase):
    def launcher(self, *arguments):
        argv = [str(PATHS.launcher), "--self-test", *arguments]
        return subprocess.run(argv, capture_output=True, encoding="utf-8", timeout=60, check=False)

    def refused(self, *arguments):
        done = self.launcher(*arguments)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, "")
        self.assertTrue(done.stderr.startswith("dwds-launcher: "))
        return done.stderr

    def test_choices_sent_come_back_the_same_without_a_window(self):
        self_test(PATHS)

    def test_every_resolution_and_aspect_comes_back(self):
        for res in (480, 720, 1080, 1440, 2160):
            for aspect in ("4:3", "16:9", "21:9"):
                with self.subTest(res=res, aspect=aspect):
                    argv = launcher_argv(PATHS, Settings(res, aspect, False, 0), None, None)
                    done = self.launcher(*argv[1:])
                    self.assertEqual(done.returncode, 0)
                    self.assertEqual(
                        json.loads(done.stdout),
                        {"res": res, "aspect": aspect, "fullscreen": False, "volume": 0, "iso": ""},
                    )

    def test_image_with_quotes_and_accents_comes_back_the_same(self):
        image = '/jogos "de" ps2/edição do dono.iso'
        done = self.launcher(*VALID, "--iso", image)
        self.assertEqual(json.loads(done.stdout)["iso"], image)

    def test_answer_is_one_line(self):
        done = self.launcher(*launcher_argv(PATHS, SELF_TEST.settings, None, None)[1:])
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertTrue(done.stdout.endswith("\n"))

    def test_bad_arguments_are_refused(self):
        bad = {
            "resolução": [
                "--res",
                "900",
                "--aspect",
                "16:9",
                "--volume",
                "80",
                "--fullscreen",
                "0",
            ],
            "proporção": [
                "--res",
                "720",
                "--aspect",
                "16:10",
                "--volume",
                "80",
                "--fullscreen",
                "0",
            ],
            "volume": ["--res", "720", "--aspect", "16:9", "--volume", "101", "--fullscreen", "0"],
            "tela cheia": [
                "--res",
                "720",
                "--aspect",
                "16:9",
                "--volume",
                "80",
                "--fullscreen",
                "s",
            ],
            "--fullscreen": ["--res", "720", "--aspect", "16:9", "--volume", "80"],
            "--saves": VALID[:-2],
            "--title": [*VALID[:-4], *VALID[-2:]],
            "--iso": [*VALID, "--iso"],
            "--janela": [*VALID, "--janela"],
        }
        for expected, arguments in bad.items():
            with self.subTest(arguments=arguments):
                self.assertIn(expected, self.refused(*arguments))


if __name__ == "__main__":
    unittest.main()
