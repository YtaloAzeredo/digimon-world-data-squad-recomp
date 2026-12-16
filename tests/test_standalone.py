import unittest

from tools.paths import Paths

COPIED = (
    "toolkit/CMakeLists.txt",
    "toolkit/LICENSE",
    "toolkit/README.md",
    "toolkit/scripts/setup.sh",
    "toolkit/scripts/port.sh",
    "toolkit/scripts/disc.py",
    "toolkit/runtime/src/gs/gpu/gpu.cpp",
    "toolkit/runtime/src/ipu/NOTICE",
    "toolkit/recomp/main.cpp",
    "toolkit/host/main.cpp",
    "src/hooks/widescreen.cpp",
    "config/probes.txt",
    "config/entries.txt",
)
OWN_FILES = ("CMakeLists.txt", "ruff.toml", "dwds", ".gitignore", "CLAUDE.md", "README.md")
ORIGINS = (
    "https://github.com/snuri00/ps2-web-recomp",
    "36006f7001ed00bfb3db56916ec21c93274874c9",
    "https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp",
    "82393874c620f05e05b49152d2e43f3ef3ef7ee9",
    "Copyright (c) 2026 Samir Nuri",
    "Copyright (c) 2026 Lorran Aguiar",
)


class StandaloneTest(unittest.TestCase):
    def setUp(self):
        self.root = Paths.discover().root

    def test_project_has_no_submodules(self):
        self.assertFalse((self.root / ".gitmodules").exists())

    def test_everything_the_build_needs_is_inside_the_project(self):
        for relative in COPIED:
            with self.subTest(file=relative):
                self.assertTrue((self.root / relative).is_file())

    def test_nothing_of_ours_points_to_a_checkout_of_another_project(self):
        files = [self.root / name for name in OWN_FILES]
        files += sorted((self.root / "tools").glob("*.py"))
        for file in files:
            with self.subTest(file=file.name):
                self.assertNotIn("thirdparty", file.read_text(encoding="utf-8"))

    def test_no_patch_series_is_left_to_apply_over_the_toolkit(self):
        self.assertFalse((self.root / "patches").exists())

    def test_notices_record_where_the_copied_code_came_from(self):
        notices = (self.root / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        for origin in ORIGINS:
            with self.subTest(origin=origin):
                self.assertIn(origin, notices)


if __name__ == "__main__":
    unittest.main()
