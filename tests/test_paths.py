import unittest
from pathlib import Path

from tools.paths import Paths

EXPECTED = {
    "toolkit": "thirdparty/ps2-web-recomp",
    "port": "thirdparty/dwds-port",
    "port_patch": "thirdparty/dwds-port/patches/ps2recomp-dwds.patch",
    "port_entries": "thirdparty/dwds-port/config/entries.txt",
    "port_probes": "thirdparty/dwds-port/config/probes.txt",
    "own_patches": "patches/toolkit",
    "own_entries": "config/entries.txt",
    "env_file": ".env",
    "build": "build",
    "patch_stamp": "build/toolkit-patches.stamp",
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
    "eerecomp": "thirdparty/ps2-web-recomp/build/tools/eerecomp",
    "vurecomp": "thirdparty/ps2-web-recomp/build/tools/vurecomp",
    "memcard": "save_data/dwds.ps2",
    "states": "save_data/states",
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
        for name in ("game_data", "generated", "game_build", "smoke_dir", "run_log", "patch_stamp"):
            with self.subTest(name=name):
                self.assertIn(paths.build, getattr(paths, name).parents)
        self.assertEqual(paths.memcard.parent, Path("/r/save_data"))


if __name__ == "__main__":
    unittest.main()
