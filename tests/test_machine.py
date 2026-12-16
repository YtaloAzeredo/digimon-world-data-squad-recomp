import subprocess
import unittest

from tools.machine import (
    check_requirements,
    default_jobs,
    detect_jobs,
    find_bash,
    parse_version,
    tool_env,
)

HEALTHY = {
    "cmake": ("/opt/homebrew/bin/cmake", "cmake version 4.5.1"),
    "ninja": ("/opt/homebrew/bin/ninja", "1.13.2"),
    "clang++": ("/usr/bin/clang++", "Apple clang version 17.0.0"),
    "swiftc": (
        "/usr/bin/swiftc",
        "swift-driver version: 1.127.15 Apple Swift version 6.2.4 (swiftlang-6.2.4.1.4)",
    ),
    "bash": ("/opt/homebrew/bin/bash", "GNU bash, version 5.3.20(1)-release"),
    "curl": ("/usr/bin/curl", "curl 8.7.1"),
    "unzip": ("/usr/bin/unzip", "UnZip 6.00"),
    "sdl2-config": ("/opt/homebrew/bin/sdl2-config", "2.32.10"),
}


class MachineTest(unittest.TestCase):
    def which(self, found):
        return lambda name: found.get(name)

    def fake_run(self, versions, failing=()):
        def fake(argv, **kwargs):
            if argv[0] not in versions:
                raise FileNotFoundError(argv[0])
            code = 1 if argv[0] in failing else 0
            return subprocess.CompletedProcess(
                argv, code, stdout=f"version {versions[argv[0]]}\n", stderr=""
            )

        return fake

    def machine(self, **changes):
        tools = dict(HEALTHY)
        tools.update(changes)
        tools = {name: value for name, value in tools.items() if value is not None}
        which = self.which({name: path for name, (path, _) in tools.items()})
        run = self.fake_run({path: text for path, text in tools.values()})
        return which, run

    def requirement(self, name, which, run, python=(3, 9, 6)):
        found = [
            r
            for r in check_requirements(which, run, extra_bash=(), python=python)
            if r.name == name
        ]
        self.assertEqual(len(found), 1)
        return found[0]

    def test_parse_version(self):
        self.assertEqual(parse_version("cmake version 4.2.3\n"), (4, 2, 3))
        self.assertEqual(
            parse_version("GNU bash, version 3.2.57(1)-release (arm64-apple-darwin25)"), (3, 2, 57)
        )
        self.assertEqual(parse_version("1.13.2"), (1, 13, 2))
        self.assertEqual(parse_version("sem número"), ())

    def test_system_bash_3_only_is_not_enough(self):
        which = self.which({"bash": "/bin/bash"})
        self.assertIsNone(find_bash(which, self.fake_run({"/bin/bash": "3.2.57"}), extra=()))

    def test_homebrew_bash_found_even_when_not_first_in_path(self):
        run = self.fake_run({"/bin/bash": "3.2.57", "/opt/homebrew/bin/bash": "5.3.9"})
        self.assertEqual(
            find_bash(self.which({"bash": "/bin/bash"}), run), "/opt/homebrew/bin/bash"
        )

    def test_bash_on_path_wins_when_new_enough(self):
        run = self.fake_run({"/custom/bash": "5.2.0", "/opt/homebrew/bin/bash": "5.3.9"})
        self.assertEqual(find_bash(self.which({"bash": "/custom/bash"}), run), "/custom/bash")

    def test_no_bash_anywhere_is_none(self):
        self.assertIsNone(find_bash(self.which({}), self.fake_run({})))

    def test_tool_env_puts_bash_dir_first(self):
        env = tool_env({"PATH": "/usr/bin:/bin", "HOME": "/h"}, "/opt/homebrew/bin/bash")
        self.assertEqual(env["PATH"].split(":"), ["/opt/homebrew/bin", "/usr/bin", "/bin"])
        self.assertEqual(env["HOME"], "/h")

    def test_tool_env_does_not_change_the_given_mapping(self):
        original = {"PATH": "/usr/bin"}
        tool_env(original, "/opt/homebrew/bin/bash")
        self.assertEqual(original, {"PATH": "/usr/bin"})

    def test_healthy_machine_has_every_requirement_ok(self):
        which, run = self.machine()
        requirements = check_requirements(which, run, extra_bash=(), python=(3, 9, 6))
        self.assertEqual([r.name for r in requirements if not r.ok], [])
        self.assertEqual(
            [r.name for r in requirements],
            ["python", "clang++", "swiftc", "cmake", "ninja", "bash", "curl", "unzip", "sdl2"],
        )

    def test_swift_compiler_shows_the_version_of_the_language_not_of_the_driver(self):
        which, run = self.machine()
        req = self.requirement("swiftc", which, run)
        self.assertTrue(req.ok)
        self.assertIn("6.2.4", req.detail)
        self.assertNotIn("1.127.15", req.detail)

    def test_swift_compiler_without_the_driver_line_still_shows_its_version(self):
        which, run = self.machine(swiftc=("/usr/bin/swiftc", "Apple Swift version 5.9 (x)"))
        self.assertIn("5.9", self.requirement("swiftc", which, run).detail)

    def test_swift_compiler_that_names_itself_another_way_still_shows_a_version(self):
        which, run = self.machine(swiftc=("/usr/bin/swiftc", "swiftc 7.1.2"))
        self.assertIn("7.1.2", self.requirement("swiftc", which, run).detail)

    def test_missing_swift_compiler_is_reported(self):
        which, run = self.machine(swiftc=None)
        req = self.requirement("swiftc", which, run)
        self.assertFalse(req.ok)
        self.assertIn("xcode-select --install", req.hint)

    def test_missing_bash4_is_reported_with_brew_hint(self):
        which, run = self.machine(bash=("/bin/bash", "GNU bash, version 3.2.57(1)-release"))
        req = self.requirement("bash", which, run)
        self.assertFalse(req.ok)
        self.assertIn("brew install bash", req.hint)

    def test_old_cmake_is_reported(self):
        which, run = self.machine(cmake=("/usr/local/bin/cmake", "cmake version 3.16.3"))
        req = self.requirement("cmake", which, run)
        self.assertFalse(req.ok)
        self.assertIn("3.16.3", req.detail)
        self.assertIn("3.20", req.detail)
        self.assertIn("brew install cmake", req.hint)

    def test_missing_ninja_is_reported(self):
        which, run = self.machine(ninja=None)
        req = self.requirement("ninja", which, run)
        self.assertFalse(req.ok)
        self.assertIn("brew install ninja", req.hint)

    def test_missing_sdl2_is_reported(self):
        which, run = self.machine(**{"sdl2-config": None})
        req = self.requirement("sdl2", which, run)
        self.assertFalse(req.ok)
        self.assertIn("brew install sdl2", req.hint)

    def test_compiler_that_does_not_run_is_reported(self):
        which, _ = self.machine()
        run = self.fake_run(
            {path: text for path, text in HEALTHY.values()}, failing=("/usr/bin/clang++",)
        )
        req = self.requirement("clang++", which, run)
        self.assertFalse(req.ok)
        self.assertIn("xcode-select --install", req.hint)

    def test_old_python_is_reported(self):
        which, run = self.machine()
        req = self.requirement("python", which, run, python=(3, 8, 10))
        self.assertFalse(req.ok)
        self.assertIn("3.8.10", req.detail)

    def test_default_jobs(self):
        gib = 1024**3
        self.assertEqual(default_jobs(10, 16 * gib), 5)
        self.assertEqual(default_jobs(4, 4 * gib), 1)
        self.assertEqual(default_jobs(2, 64 * gib), 2)
        self.assertEqual(default_jobs(8, 1 * gib), 1)

    def test_detect_jobs_is_at_least_one(self):
        self.assertGreaterEqual(detect_jobs(), 1)


if __name__ == "__main__":
    unittest.main()
