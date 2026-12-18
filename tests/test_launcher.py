import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.errors import DwdsError
from tools.launcher import (
    SELF_TEST,
    Choice,
    LauncherError,
    ask,
    build_launcher,
    compile_argv,
    launcher_argv,
    parse_choice,
    self_test,
)
from tools.paths import Paths
from tools.settings import Settings

CHOSEN = Settings(res=1440, aspect="21:9", fullscreen=True, volume=35)
IMAGE = Path("/jogos de ps2/Jogo de PS2 - Disco 1.iso")


def answer(**changes):
    fields = {"res": 1080, "aspect": "16:9", "fullscreen": False, "volume": 80, "iso": str(IMAGE)}
    fields.update(changes)
    return json.dumps(fields) + "\n"


class LauncherCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.calls = []

    def never(self, argv, **options):
        self.fail(f"não devia executar {argv}")

    def replying(self, stdout="", code=0, stderr=""):
        def fake(argv, **options):
            self.calls.append((list(argv), options))
            return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr=stderr)

        return fake


class ArgvTest(LauncherCase):
    def test_window_opens_with_the_given_choices(self):
        self.assertEqual(
            launcher_argv(self.paths, CHOSEN, None, None),
            [
                str(self.paths.launcher),
                "--title",
                "DWDS Recomp",
                "--saves",
                str(self.paths.memcard.parent),
            ]
            + ["--res", "1440", "--aspect", "21:9", "--volume", "35", "--fullscreen", "1"],
        )

    def test_window_mode_is_sent_as_zero(self):
        argv = launcher_argv(self.paths, Settings(), None, None)
        self.assertEqual(argv[-2:], ["--fullscreen", "0"])

    def test_image_and_notice_are_sent_only_when_there_are_any(self):
        argv = launcher_argv(self.paths, CHOSEN, IMAGE, "disco não suportado")
        self.assertEqual(argv[-4:], ["--iso", str(IMAGE), "--notice", "disco não suportado"])
        self.assertNotIn("--iso", launcher_argv(self.paths, CHOSEN, None, "x"))
        self.assertNotIn("--notice", launcher_argv(self.paths, CHOSEN, IMAGE, None))


class ParseChoiceTest(unittest.TestCase):
    def test_nothing_printed_means_cancelled(self):
        self.assertIsNone(parse_choice(""))
        self.assertIsNone(parse_choice("\n"))

    def test_choices_come_back_with_the_image(self):
        self.assertEqual(parse_choice(answer()), Choice(Settings(1080, "16:9", False, 80), IMAGE))

    def test_empty_image_means_none_chosen(self):
        self.assertIsNone(parse_choice(answer(iso="")).iso)

    def test_anything_else_is_an_error_that_shows_what_came(self):
        bad = (
            "Jogar\n",
            "[1080]\n",
            answer(res=900),
            answer(aspect="16:10"),
            answer(fullscreen=1),
            answer(volume=101),
            answer(volume="80"),
            answer(iso=None),
            answer(iso=7),
            '{"res": 1080}\n',
        )
        for text in bad:
            with self.subTest(text=text):
                with self.assertRaises(LauncherError) as raised:
                    parse_choice(text)
                self.assertIn(text.strip()[:20], str(raised.exception))

    def test_launcher_error_is_an_expected_error(self):
        self.assertTrue(issubclass(LauncherError, DwdsError))


class AskTest(LauncherCase):
    def test_runs_the_launcher_and_returns_what_was_chosen(self):
        choice = ask(self.paths, CHOSEN, IMAGE, None, run=self.replying(answer(volume=10)))
        self.assertEqual(choice, Choice(Settings(1080, "16:9", False, 10), IMAGE))
        argv, options = self.calls[0]
        self.assertEqual(argv, launcher_argv(self.paths, CHOSEN, IMAGE, None))
        self.assertTrue(options["capture_output"])
        self.assertEqual(options["encoding"], "utf-8")

    def test_closing_the_window_returns_none(self):
        self.assertIsNone(ask(self.paths, CHOSEN, IMAGE, None, run=self.replying("")))

    def test_launcher_that_fails_is_an_error_with_its_own_message(self):
        failing = self.replying("", code=2, stderr="opção desconhecida: --x\n")
        with self.assertRaisesRegex(LauncherError, r"código 2.*opção desconhecida: --x"):
            ask(self.paths, CHOSEN, IMAGE, None, run=failing)

    def test_launcher_that_crashes_after_printing_is_still_an_error(self):
        with self.assertRaisesRegex(LauncherError, "código -11"):
            ask(self.paths, CHOSEN, IMAGE, None, run=self.replying(answer(), code=-11))


class BuildTest(LauncherCase):
    def source(self, moment=1_700_000_100, name="main.swift"):
        file = self.paths.launcher_source.with_name(name)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("")
        os.utime(file, (moment, moment))
        return file

    def binary(self, moment):
        self.paths.launcher.parent.mkdir(parents=True, exist_ok=True)
        self.paths.launcher.write_text("")
        os.utime(self.paths.launcher, (moment, moment))

    def test_every_source_is_compiled_together(self):
        main = self.source()
        disc = self.source(name="Disc.swift")
        self.assertEqual(
            compile_argv(self.paths, self.paths.launcher),
            ["swiftc", "-swift-version", "5", "-O"]
            + ["-o", str(self.paths.launcher), str(disc), str(main)],
        )

    def test_oldest_macos_is_optional(self):
        self.source()
        argv = compile_argv(self.paths, Path("/app/launcher"), "13.3")
        at = argv.index("-target")
        self.assertEqual(
            argv[at : at + 4], ["-target", "arm64-apple-macos13.3", "-o", "/app/launcher"]
        )

    def test_first_build_compiles_into_the_build_folder(self):
        self.source()
        self.assertTrue(build_launcher(self.paths, {"PATH": "/x"}, run=self.replying()))
        argv, options = self.calls[0]
        self.assertEqual(argv, compile_argv(self.paths, self.paths.launcher))
        self.assertEqual(options["env"], {"PATH": "/x"})
        self.assertTrue(self.paths.launcher.parent.is_dir())

    def test_binary_newer_than_the_source_is_not_compiled_again(self):
        self.source()
        self.binary(1_700_000_200)
        self.assertFalse(build_launcher(self.paths, {}, run=self.never))

    def test_source_newer_than_the_binary_is_compiled_again(self):
        self.source()
        self.binary(1_700_000_000)
        self.assertTrue(build_launcher(self.paths, {}, run=self.replying()))
        self.assertEqual(len(self.calls), 1)

    def test_any_source_newer_than_the_binary_is_enough(self):
        self.source()
        self.binary(1_700_000_200)
        self.source(1_700_000_300, "Disc.swift")
        self.assertTrue(build_launcher(self.paths, {}, run=self.replying()))

    def test_source_that_does_not_compile_is_an_error(self):
        self.source()
        with self.assertRaisesRegex(LauncherError, "não compilou.*código 1"):
            build_launcher(self.paths, {}, run=self.replying(code=1))

    def test_missing_source_is_named_before_anything_runs(self):
        with self.assertRaisesRegex(LauncherError, "launcher/macos/main.swift"):
            build_launcher(self.paths, {}, run=self.never)


class SelfTestTest(LauncherCase):
    def echo(self, **changes):
        fields = {
            "res": SELF_TEST.settings.res,
            "aspect": SELF_TEST.settings.aspect,
            "fullscreen": SELF_TEST.settings.fullscreen,
            "volume": SELF_TEST.settings.volume,
            "iso": str(SELF_TEST.iso),
        }
        fields.update(changes)
        return self.replying(json.dumps(fields) + "\n")

    def test_sample_choices_are_not_the_defaults_and_the_image_has_spaces(self):
        defaults = Settings()
        for field in ("res", "aspect", "fullscreen", "volume"):
            with self.subTest(field=field):
                self.assertNotEqual(getattr(SELF_TEST.settings, field), getattr(defaults, field))
        self.assertIn(" ", str(SELF_TEST.iso))

    def test_launcher_runs_without_a_window_and_gets_the_sample_choices(self):
        self_test(self.paths, run=self.echo())
        argv, _ = self.calls[0]
        self.assertEqual(argv[:2], [str(self.paths.launcher), "--self-test"])
        self.assertIn(str(SELF_TEST.iso), argv)
        self.assertIn(str(SELF_TEST.settings.volume), argv)

    def test_answer_different_from_what_was_sent_is_an_error(self):
        with self.assertRaisesRegex(LauncherError, "diferentes"):
            self_test(self.paths, run=self.echo(volume=100))

    def test_launcher_that_does_not_finish_is_an_error(self):
        def stuck(argv, **options):
            raise subprocess.TimeoutExpired(argv, options["timeout"])

        with self.assertRaisesRegex(LauncherError, "não terminou"):
            self_test(self.paths, run=stuck)

    def test_no_answer_is_an_error(self):
        with self.assertRaisesRegex(LauncherError, "diferentes"):
            self_test(self.paths, run=self.replying(""))


if __name__ == "__main__":
    unittest.main()
