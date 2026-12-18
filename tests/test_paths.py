import unittest
from pathlib import Path

from tools.paths import Paths

EXPECTED = {
    "toolkit": "toolkit",
    "gpu_library": "toolkit/third_party/wgpu-native/lib/libwgpu_native.a",
    "probes": "config/probes.txt",
    "known_entries": "config/entries.txt",
    "env_file": ".env",
    "build": "build",
    "game_data": "build/game-data",
    "disc_dir": "build/game-data/disc",
    "elf": "build/game-data/disc/SLUS_215.98",
    "iso_link": "build/game-data/disc.iso",
    "entries": "build/game-data/entries.txt",
    "vu1": "build/game-data/vu1",
    "generated": "build/generated",
    "game_build": "build/game",
    "exe": "build/game/dwds_recomp",
    "toolkit_tests": "build/toolkit-tests",
    "smoke_dir": "build/smoke",
    "run_log": "build/last-run.log",
    "run_logs": "build/runs",
    "eerecomp": "toolkit/build/tools/eerecomp",
    "vurecomp": "toolkit/build/tools/vurecomp",
    "memcard": "save_data/dwds.ps2",
    "states": "save_data/states",
    "settings": "save_data/settings.json",
    "launcher_source": "launcher/macos/main.swift",
    "launcher": "build/launcher/dwds-launcher",
    "vu_programs": "config/vu1-programs.txt",
    "conversion": "launcher/conversion",
    "app_build": "build/app",
    "app_deps": "build/app/deps",
    "app_icon": "launcher/icon/main.swift",
    "licenses": "launcher/licenses",
}


class PathsTest(unittest.TestCase):
    def test_discover_finds_the_project_root(self):
        self.assertTrue((Paths.discover().root / "dwds").is_file())

    def test_every_location_hangs_from_the_root(self):
        paths = Paths(Path("/r"))
        for name, relative in EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(getattr(paths, name), Path("/r") / relative)

    def test_generated_and_saved_files_stay_in_ignored_folders(self):
        paths = Paths(Path("/r"))
        for name in ("game_data", "generated", "game_build", "smoke_dir", "run_log", "launcher"):
            with self.subTest(name=name):
                self.assertIn(paths.build, getattr(paths, name).parents)
        self.assertEqual(paths.memcard.parent, Path("/r/save_data"))
        self.assertEqual(paths.settings.parent, Path("/r/save_data"))


if __name__ == "__main__":
    unittest.main()
