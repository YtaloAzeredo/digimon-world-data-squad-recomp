import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.build_cmd import BuildError, build_argv, configure_argv, run_build
from tools.errors import DwdsError
from tools.paths import Paths


class BuildTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.calls = []
        self.failing = None

    def write(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")

    def prepare(self):
        self.write(self.paths.generated / "table.cpp")
        self.write(self.paths.toolkit / "third_party" / "wgpu-native" / "lib" / "libwgpu_native.a")

    def never(self, argv, **kwargs):
        self.fail(f"não devia executar {argv}")

    def fake(self, argv, **kwargs):
        step = "build" if "--build" in argv else "configure"
        self.calls.append((step, argv, kwargs))
        if step == self.failing:
            return subprocess.CompletedProcess(argv, 1)
        if step == "configure":
            self.write(self.paths.game_build / "build.ninja")
        return subprocess.CompletedProcess(argv, 0)

    def steps(self):
        return [step for step, _, _ in self.calls]

    def test_build_before_regen_says_which_command_to_run(self):
        with self.assertRaisesRegex(DwdsError, "dwds regen"):
            run_build(self.paths, 2, {}, run=self.never)

    def test_build_without_the_gpu_library_says_to_run_setup(self):
        self.write(self.paths.generated / "table.cpp")
        with self.assertRaisesRegex(DwdsError, "dwds setup"):
            run_build(self.paths, 2, {}, run=self.never)

    def test_configures_once_then_only_builds(self):
        self.prepare()
        run_build(self.paths, 2, {}, run=self.fake)
        run_build(self.paths, 2, {}, run=self.fake)
        self.assertEqual(self.steps(), ["configure", "build", "build"])

    def test_environment_is_passed_to_the_tools(self):
        self.prepare()
        run_build(self.paths, 2, {"PATH": "/x"}, run=self.fake)
        self.assertEqual([kwargs["env"] for _, _, kwargs in self.calls], [{"PATH": "/x"}] * 2)

    def test_configure_argv_uses_ninja_release_and_clang(self):
        argv = configure_argv(self.paths)
        self.assertEqual(
            argv[:5], ["cmake", "-S", str(self.paths.root), "-B", str(self.paths.game_build)]
        )
        self.assertEqual(argv[5:7], ["-G", "Ninja"])
        self.assertIn("-DCMAKE_BUILD_TYPE=Release", argv)
        self.assertIn("-DCMAKE_CXX_COMPILER=clang++", argv)
        self.assertIn("-DCMAKE_C_COMPILER=clang", argv)

    def test_build_argv_limits_jobs(self):
        argv = build_argv(self.paths, 5)
        self.assertEqual(argv[:3], ["cmake", "--build", str(self.paths.game_build)])
        self.assertEqual(argv[-2:], ["-j", "5"])

    def test_failed_configure_raises_and_does_not_build(self):
        self.prepare()
        self.failing = "configure"
        with self.assertRaisesRegex(BuildError, "não configurou"):
            run_build(self.paths, 2, {}, run=self.fake)
        self.assertEqual(self.steps(), ["configure"])

    def test_failed_build_raises(self):
        self.prepare()
        self.failing = "build"
        with self.assertRaisesRegex(BuildError, "não compilou"):
            run_build(self.paths, 2, {}, run=self.fake)


if __name__ == "__main__":
    unittest.main()
