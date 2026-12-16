import contextlib
import hashlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.isobuilder import build_iso
from tools import build_cmd, disc, machine, regen, run_cmd, setup_cmd, smoke, test_cmd
from tools.cli import COMMANDS, main
from tools.errors import DwdsError
from tools.paths import Paths


class CliCase(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()


class CliTest(CliCase):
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

    def crash(self, error):
        def boom(args, paths):
            raise error

        with mock.patch.dict(COMMANDS, {"boom": boom}):
            return self.run_main(["boom"])

    def test_missing_tool_points_to_doctor_without_traceback(self):
        code, _, err = self.crash(FileNotFoundError(2, "No such file or directory", "cmake"))
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        self.assertIn("cmake", err)
        self.assertIn("./dwds doctor", err)

    def test_file_that_cannot_be_read_is_reported_without_traceback(self):
        code, _, err = self.crash(PermissionError(13, "Permission denied", "/x/Disco.iso"))
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        self.assertIn("/x/Disco.iso", err)
        self.assertNotIn("doctor", err)

    def test_interrupting_with_ctrl_c_exits_130_without_traceback(self):
        code, _, err = self.crash(KeyboardInterrupt())
        self.assertEqual(code, 130)
        self.assertEqual(err.strip(), "dwds: interrompido")

    def test_command_receives_project_paths_and_its_result_is_the_exit_code(self):
        seen = []

        def probe(args, paths):
            seen.append(paths)
            return 7

        with mock.patch.dict(COMMANDS, {"probe": probe}):
            code, _, _ = self.run_main(["probe"])
        self.assertEqual(code, 7)
        self.assertTrue((seen[0].root / "dwds").is_file())


class VerifyCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)

    def test_file_that_is_not_an_iso_fails_cleanly(self):
        fake = self.tmp / "Arquivo Renomeado.iso"
        fake.write_bytes(b"7z\xbc\xaf" + b"\0" * 70000)
        code, _, err = self.run_main(["verify", "--iso", str(fake)])
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        self.assertNotIn("Traceback", err)

    def test_missing_image_fails_cleanly(self):
        code, _, err = self.run_main(["verify", "--iso", str(self.tmp / "sumiu.iso")])
        self.assertEqual(code, 1)
        self.assertIn("não encontrada", err)

    def test_supported_disc_is_reported_with_serial_and_hash(self):
        image = self.tmp / "Disco de Teste.iso"
        cnf = b"BOOT2 = cdrom0:\\SLUS_215.98;1\r\n"
        image.write_bytes(build_iso({"SYSTEM.CNF": cnf, "SLUS_215.98": b"elf"}))
        digest = hashlib.sha1(b"elf").hexdigest()
        with mock.patch.object(disc, "ELF_SHA1", digest):
            code, out, _ = self.run_main(["verify", "--iso", str(image)])
        self.assertEqual(code, 0)
        self.assertIn("SLUS_215.98", out)
        self.assertIn(digest, out)


class DoctorCommandTest(CliCase):
    def doctor(self, requirements):
        with mock.patch.object(machine, "check_requirements", return_value=requirements):
            return self.run_main(["doctor"])

    def test_everything_present_returns_0_and_lists_each_tool(self):
        code, out, _ = self.doctor(
            [machine.Requirement("cmake", True, "4.5.1", "brew install cmake")]
        )
        self.assertEqual(code, 0)
        self.assertIn("cmake", out)
        self.assertIn("4.5.1", out)
        self.assertNotIn("brew install", out)

    def test_missing_tool_returns_1_and_shows_the_hint(self):
        missing = machine.Requirement("ninja", False, "não encontrado", "brew install ninja")
        code, out, _ = self.doctor([machine.Requirement("cmake", True, "4.5.1", "x"), missing])
        self.assertEqual(code, 1)
        self.assertIn("ninja", out)
        self.assertIn("brew install ninja", out)


class SetupCommandTest(CliCase):
    def test_without_bash_4_points_to_doctor(self):
        with mock.patch.object(machine, "find_bash", return_value=None):
            code, _, err = self.run_main(["setup"])
        self.assertEqual(code, 1)
        self.assertIn("dwds doctor", err)

    def test_setup_prepares_the_toolkit_with_the_bash_found(self):
        with (
            mock.patch.object(machine, "find_bash", return_value="/x/bash"),
            mock.patch.object(setup_cmd, "run_setup") as run_setup,
        ):
            code, out, _ = self.run_main(["setup"])
        self.assertEqual(code, 0)
        self.assertEqual(run_setup.call_args.args[2], "/x/bash")
        self.assertEqual(run_setup.call_args.kwargs, {})
        self.assertIn("toolkit pronto", out)

    def test_setup_has_no_force_option_now_that_there_are_no_patches_to_reapply(self):
        with mock.patch.object(setup_cmd, "run_setup") as run_setup:
            code, _, _ = self.run_main(["setup", "--force"])
        self.assertEqual(code, 2)
        run_setup.assert_not_called()


class RegenCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.image = Path(holder.name).resolve() / "Digimon World - Data Squad.iso"
        self.image.write_bytes(b"x")

    def regen(self, *arguments):
        with (
            mock.patch.object(machine, "find_bash", return_value="/x/bash"),
            mock.patch.object(disc, "verify"),
            mock.patch.object(regen, "run_regen") as run_regen,
        ):
            code, _, _ = self.run_main(["regen", "--iso", str(self.image), *arguments])
        return code, run_regen.call_args

    def test_file_that_is_not_the_disc_is_refused_before_anything_runs(self):
        with (
            mock.patch.object(machine, "find_bash", return_value="/x/bash"),
            mock.patch.object(regen, "run_regen") as run_regen,
        ):
            code, _, err = self.run_main(["regen", "--explore", "--iso", str(self.image)])
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        run_regen.assert_not_called()

    def test_plain_regen_does_not_explore(self):
        code, call = self.regen()
        self.assertEqual(code, 0)
        self.assertEqual(call.args[1], self.image)
        self.assertFalse(call.args[2])
        self.assertEqual(call.args[3], [])
        self.assertEqual(call.args[5], "/x/bash")

    def test_explore_and_extra_arguments_reach_the_regen(self):
        _, call = self.regen("--explore", "--", "--frames", "600")
        self.assertTrue(call.args[2])
        self.assertEqual(call.args[3], ["--frames", "600"])


class BuildCommandTest(CliCase):
    def build(self, *arguments):
        with (
            mock.patch.object(machine, "detect_jobs", return_value=4),
            mock.patch.object(build_cmd, "run_build") as run_build,
        ):
            code, _, _ = self.run_main(["build", *arguments])
        return code, run_build

    def test_default_jobs_come_from_the_machine(self):
        code, run_build = self.build()
        self.assertEqual(code, 0)
        self.assertEqual(run_build.call_args.args[1], 4)

    def test_jobs_option_wins(self):
        _, run_build = self.build("--jobs", "3")
        self.assertEqual(run_build.call_args.args[1], 3)

    def test_jobs_must_be_positive(self):
        code, run_build = self.build("--jobs", "0")
        self.assertEqual(code, 2)
        run_build.assert_not_called()


class SmokeCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.image = Path(holder.name).resolve() / "Digimon World - Data Squad.iso"
        self.image.write_bytes(b"x")

    def test_exit_code_is_the_smoke_result_and_the_image_is_passed(self):
        with (
            mock.patch.object(disc, "verify"),
            mock.patch.object(smoke, "run_smoke", return_value=1) as run_smoke,
        ):
            code, _, _ = self.run_main(["smoke", "--iso", str(self.image)])
        self.assertEqual(code, 1)
        self.assertEqual(run_smoke.call_args.args[1], self.image)

    def test_file_that_is_not_the_disc_is_refused_before_anything_runs(self):
        with mock.patch.object(smoke, "run_smoke", return_value=0) as run_smoke:
            code, _, err = self.run_main(["smoke", "--iso", str(self.image)])
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        run_smoke.assert_not_called()


class RunCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.image = Path(holder.name).resolve() / "Digimon World - Data Squad.iso"
        self.image.write_bytes(b"x")

    def play(self, *arguments):
        with (
            mock.patch.object(disc, "verify"),
            mock.patch.object(run_cmd, "run_game", return_value=0) as run_game,
        ):
            code, _, err = self.run_main(["run", "--iso", str(self.image), *arguments])
        return code, run_game, err

    def test_file_that_is_not_the_disc_is_refused_before_the_game_opens(self):
        with mock.patch.object(run_cmd, "run_game", return_value=0) as run_game:
            code, _, err = self.run_main(["run", "--iso", str(self.image)])
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("dwds: "))
        run_game.assert_not_called()

    def test_defaults_are_16_9_at_720(self):
        code, run_game, _ = self.play()
        self.assertEqual(code, 0)
        self.assertEqual(run_game.call_args.args[1:6], (self.image, "16:9", 720, False, []))

    def test_options_and_extra_arguments_reach_the_game(self):
        _, run_game, _ = self.play(
            "--aspect", "21:9", "--res", "1440", "--fullscreen", "--", "--frames", "900"
        )
        self.assertEqual(run_game.call_args.args[2:6], ("21:9", 1440, True, ["--frames", "900"]))

    def test_unsupported_resolution_is_refused_by_the_parser(self):
        code, run_game, _ = self.play("--res", "900")
        self.assertEqual(code, 2)
        run_game.assert_not_called()


class InstallCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.iso = Path(holder.name).resolve() / "Digimon World - Data Squad.iso"
        self.iso.write_bytes(b"x")
        self.steps = []
        self.failing = None
        self.code = None

    def fail_at(self, step):
        self.failing = step

    def step(self, name):
        def record(*arguments, **options):
            label = "regen:explore" if name == "regen" and arguments[2] else name
            self.steps.append(label)
            self.seen[name] = arguments
            if self.failing == name:
                raise DwdsError(f"{name} falhou")

        return record

    def recorded(self, argv):
        self.seen = {}
        with (
            mock.patch.object(machine, "find_bash", return_value="/x/bash"),
            mock.patch.object(machine, "detect_jobs", return_value=4),
            mock.patch.object(disc, "verify", side_effect=self.step("verify")),
            mock.patch.object(setup_cmd, "run_setup", side_effect=self.step("setup")),
            mock.patch.object(regen, "run_regen", side_effect=self.step("regen")),
            mock.patch.object(build_cmd, "run_build", side_effect=self.step("build")),
        ):
            self.code, _, self.err = self.run_main(argv)
        return self.steps

    def test_install_runs_steps_in_order(self):
        self.assertEqual(
            self.recorded(["install", "--iso", str(self.iso)]),
            ["verify", "setup", "regen:explore", "build"],
        )
        self.assertEqual(self.code, 0)

    def test_install_stops_at_first_failure(self):
        self.fail_at("setup")
        self.assertEqual(self.recorded(["install", "--iso", str(self.iso)]), ["verify", "setup"])
        self.assertEqual(self.code, 1)
        self.assertIn("setup falhou", self.err)

    def test_install_uses_the_image_the_bash_and_the_jobs_of_the_machine(self):
        self.recorded(["install", "--iso", str(self.iso)])
        self.assertEqual(self.seen["verify"], (self.iso,))
        self.assertEqual(self.seen["setup"][2], "/x/bash")
        self.assertEqual(self.seen["regen"][1], self.iso)
        self.assertEqual(self.seen["regen"][5], "/x/bash")
        self.assertEqual(self.seen["build"][1], 4)

    def test_install_without_an_image_does_nothing(self):
        self.assertEqual(self.recorded(["install", "--iso", str(self.iso) + ".missing"]), [])
        self.assertEqual(self.code, 1)


class TestCommandTest(CliCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name).resolve()
        self.image = self.root / "Digimon World - Data Squad.iso"
        self.image.write_bytes(b"x")
        self.verify = mock.Mock()

    def check(self, *arguments, result=0):
        environ = {name: value for name, value in os.environ.items() if name != "DWDS_ISO"}
        with (
            mock.patch.dict(os.environ, environ, clear=True),
            mock.patch.object(Paths, "discover", return_value=Paths(self.root)),
            mock.patch.object(machine, "detect_jobs", return_value=4),
            mock.patch.object(disc, "verify", side_effect=self.verify),
            mock.patch.object(test_cmd, "run_tests", return_value=result) as run_tests,
        ):
            code, _, err = self.run_main(["test", *arguments])
        return code, run_tests, err

    def test_image_that_is_not_the_disc_is_an_error_and_nothing_runs(self):
        self.verify = mock.Mock(side_effect=DwdsError("não é o disco suportado"))
        code, run_tests, err = self.check("--iso", str(self.image))
        self.assertEqual(code, 1)
        self.assertIn("não é o disco suportado", err)
        run_tests.assert_not_called()

    def test_image_and_jobs_reach_the_tests(self):
        code, run_tests, _ = self.check("--iso", str(self.image))
        self.assertEqual(code, 0)
        self.assertEqual(run_tests.call_args.args[:3], (Paths(self.root), self.image, 4))

    def test_without_a_configured_image_the_tests_still_run(self):
        code, run_tests, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIsNone(run_tests.call_args.args[1])

    def test_image_that_does_not_exist_is_an_error_and_nothing_runs(self):
        code, run_tests, err = self.check("--iso", str(self.image) + ".missing")
        self.assertEqual(code, 1)
        self.assertIn("não encontrada", err)
        run_tests.assert_not_called()

    def test_exit_code_is_the_result_of_the_tests(self):
        code, _, _ = self.check(result=1)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
