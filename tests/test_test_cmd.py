import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import test_cmd
from tools.app_cmd import disk_image
from tools.launcher import LauncherError
from tools.paths import Paths


class RunTestsTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.image = self.paths.root / "Jogo de PS2 - Disco 1.iso"
        self.image.write_bytes(b"x")
        self.calls = []
        self.envs = []
        self.codes = {}
        self.smoked = []
        self.smoke_code = 0
        self.app_code = 0
        self.order = []
        self.launcher_error = None

    def ready(self):
        built = (self.paths.gpu_library, self.paths.exe, self.paths.launcher)
        for path in (self.paths.launcher_source, *built):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        os.utime(self.paths.launcher_source, (1_700_000_000, 1_700_000_000))

    def fake_run(self, argv, **options):
        self.calls.append(list(argv))
        self.envs.append(options.get("env"))
        stage = "ctest" if argv[0] == "ctest" else argv[1]
        self.order.append(stage)
        return subprocess.CompletedProcess(argv, self.codes.get(stage, 0))

    def fake_smoke(self, paths, image, env):
        self.smoked.append(image)
        self.order.append("smoke")
        return self.smoke_code

    def fake_app(self, paths, image, env):
        self.order.append("app")
        return self.app_code

    def packaged(self):
        self.ready()
        image = disk_image(self.paths)
        image.parent.mkdir(parents=True)
        image.write_bytes(b"x")

    def fake_launcher(self, paths):
        self.order.append("launcher")
        if self.launcher_error:
            raise self.launcher_error

    def check(self, image="default"):
        image = self.image if image == "default" else image
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = test_cmd.run_tests(
                self.paths,
                image,
                3,
                {"PATH": "/bin"},
                run=self.fake_run,
                smoke=self.fake_smoke,
                launcher_test=self.fake_launcher,
                app_check=self.fake_app,
            )
        return code, out.getvalue()

    def test_every_stage_runs_in_order_when_everything_is_ready(self):
        self.ready()
        code, _ = self.check()
        tests = str(self.paths.toolkit_tests)
        self.assertEqual(code, 0)
        self.assertEqual(
            self.calls,
            [
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                [
                    "cmake",
                    "-S",
                    str(self.paths.toolkit),
                    "-B",
                    tests,
                    "-G",
                    "Ninja",
                    "-DCMAKE_BUILD_TYPE=Release",
                    "-DPS2_BUILD_TESTS=ON",
                ],
                ["cmake", "--build", tests, "-j", "3"],
                ["ctest", "--test-dir", tests, "--output-on-failure"],
            ],
        )
        self.assertEqual(self.smoked, [self.image])

    def test_launcher_answers_without_a_window_after_the_toolkit_and_before_the_smoke(self):
        self.ready()
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(self.order, ["-m", "-S", "--build", "ctest", "launcher", "smoke"])
        self.assertIn("launcher ok", out)

    def test_skips_the_launcher_before_the_build_and_says_so(self):
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertNotIn("launcher", self.order)
        self.assertIn("teste do launcher pulado", out)
        self.assertIn("./dwds build", out)

    def test_launcher_older_than_its_source_is_not_approved(self):
        self.ready()
        os.utime(self.paths.launcher, (1_600_000_000, 1_600_000_000))
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertNotIn("launcher", self.order)
        self.assertNotIn("launcher ok", out)
        self.assertIn("teste do launcher pulado", out)
        self.assertIn("./dwds build", out)

    def test_launcher_that_answers_wrong_stops_before_the_smoke(self):
        self.ready()
        self.launcher_error = LauncherError("o launcher devolveu escolhas diferentes")
        with self.assertRaisesRegex(LauncherError, "diferentes"):
            self.check()
        self.assertEqual(self.smoked, [])

    def test_python_tests_run_from_the_project_root_and_see_the_image(self):
        seen = {}

        def run(argv, **options):
            seen.setdefault("options", options)
            return subprocess.CompletedProcess(argv, 0)

        with contextlib.redirect_stdout(io.StringIO()):
            test_cmd.run_tests(self.paths, self.image, 3, {"PATH": "/bin"}, run=run)
        self.assertEqual(seen["options"]["cwd"], self.paths.root)
        self.assertEqual(seen["options"]["env"]["DWDS_ISO"], str(self.image))
        self.assertEqual(seen["options"]["env"]["PATH"], "/bin")

    def test_skips_toolkit_tests_before_setup_and_says_so(self):
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(len(self.calls), 1)
        self.assertIn("testes do toolkit pulados", out)
        self.assertIn("./dwds setup", out)

    def test_skips_smoke_without_image_and_says_so(self):
        self.ready()
        code, out = self.check(image=None)
        self.assertEqual(code, 0)
        self.assertEqual(self.smoked, [])
        self.assertIn("smoke pulado", out)
        self.assertIn("--iso", out)
        self.assertNotIn("DWDS_ISO", self.envs[0])

    def test_skips_smoke_before_the_build_and_says_so(self):
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(self.smoked, [])
        self.assertIn("smoke pulado", out)
        self.assertIn("./dwds build", out)

    def test_failing_python_tests_stop_everything(self):
        self.ready()
        self.codes["-m"] = 1
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.smoked, [])
        self.assertIn("testes do Python", out)

    def test_toolkit_that_does_not_compile_stops_before_ctest(self):
        self.ready()
        self.codes["--build"] = 2
        code, _ = self.check()
        self.assertEqual(code, 1)
        self.assertNotIn("ctest", [call[0] for call in self.calls])
        self.assertEqual(self.smoked, [])

    def test_failing_toolkit_tests_stop_before_the_smoke(self):
        self.ready()
        self.codes["ctest"] = 8
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(self.smoked, [])
        self.assertIn("testes do toolkit", out)

    def test_packaged_app_is_checked_after_the_smoke(self):
        self.packaged()
        code, _ = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(self.order[-2:], ["smoke", "app"])
        self.app_code = 1
        code, _ = self.check()
        self.assertEqual(code, 1)

    def test_failing_smoke_stops_before_the_app(self):
        self.packaged()
        self.smoke_code = 1
        code, _ = self.check()
        self.assertEqual(code, 1)
        self.assertNotIn("app", self.order)

    def test_skips_the_app_before_it_is_packaged_and_says_so(self):
        self.ready()
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertNotIn("app", self.order)
        self.assertIn("conferência do app pulada", out)
        self.assertIn("./dwds app", out)

    def test_failing_smoke_is_the_result(self):
        self.ready()
        self.smoke_code = 1
        code, _ = self.check()
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
