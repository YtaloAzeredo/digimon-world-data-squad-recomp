import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.paths import Paths
from tools.setup_cmd import SetupError, link_work_dirs, run_setup

SETUP_SCRIPT = """#!/usr/bin/env bash
here="$(cd "$(dirname "$0")/.." && pwd)"
[ -z "${DWDS_TEST_FAIL:-}" ] || exit 3
mkdir -p "$here/build/tools"
printf '%s\\n%s\\n' "$1" "${PATH%%:*}" > "$here/build/tools/ran"
"""


class TempCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.paths = Paths(self.tmp)
        self.paths.toolkit.mkdir(parents=True)


class LinkWorkDirsTest(TempCase):
    def test_link_work_dirs_creates_links_and_is_idempotent(self):
        link_work_dirs(self.paths)
        link_work_dirs(self.paths)
        games = self.paths.toolkit / "games" / "dwds"
        generated = self.paths.toolkit / "generated" / "dwds"
        self.assertTrue(games.is_symlink())
        self.assertEqual(games.resolve(), self.paths.game_data.resolve())
        self.assertEqual(generated.resolve(), self.paths.generated.resolve())

    def test_link_work_dirs_creates_the_folders_the_toolkit_writes_to(self):
        link_work_dirs(self.paths)
        for folder in (self.paths.disc_dir, self.paths.vu1, self.paths.game_data / "shots"):
            self.assertTrue(folder.is_dir())
        self.assertTrue(self.paths.generated.is_dir())

    def test_files_written_through_the_link_land_in_build(self):
        link_work_dirs(self.paths)
        (self.paths.toolkit / "games" / "dwds" / "entries.txt").write_text("1c9420\n")
        self.assertEqual(self.paths.entries.read_text(), "1c9420\n")

    def test_stale_link_is_replaced(self):
        elsewhere = self.tmp / "outro lugar"
        elsewhere.mkdir()
        (self.paths.toolkit / "games").mkdir()
        (self.paths.toolkit / "games" / "dwds").symlink_to(elsewhere)
        link_work_dirs(self.paths)
        self.assertEqual(
            (self.paths.toolkit / "games" / "dwds").resolve(), self.paths.game_data.resolve()
        )

    def test_link_work_dirs_refuses_real_directory(self):
        real = self.paths.toolkit / "games" / "dwds"
        real.mkdir(parents=True)
        (real / "entries.txt").write_text("dados de alguém\n")
        with self.assertRaisesRegex(SetupError, "games/dwds"):
            link_work_dirs(self.paths)
        self.assertEqual((real / "entries.txt").read_text(), "dados de alguém\n")


class RunSetupTest(TempCase):
    def setUp(self):
        super().setUp()
        self.bash = shutil.which("bash")
        self.script = self.paths.toolkit / "scripts" / "setup.sh"
        self.script.parent.mkdir()
        self.script.write_text(SETUP_SCRIPT)
        self.calls = []

    def recording(self, argv, **options):
        self.calls.append(list(argv))
        return subprocess.run(argv, check=False, **options)

    def setup(self, **extra):
        run_setup(self.paths, {**os.environ, **extra}, self.bash, run=self.recording)

    def ran(self):
        return (self.paths.toolkit / "build" / "tools" / "ran").read_text().split("\n")

    def test_setup_builds_the_tools_natively_and_links_the_work_folders(self):
        self.setup()
        self.assertEqual(self.ran()[0], "--native-only")
        self.assertEqual(self.ran()[1], os.path.dirname(self.bash))
        self.assertTrue((self.paths.toolkit / "games" / "dwds").is_symlink())

    def test_setup_runs_only_the_script_of_our_own_toolkit(self):
        self.setup()
        self.assertEqual(self.calls, [[self.bash, str(self.script), "--native-only"]])

    def test_setup_twice_keeps_the_same_result(self):
        self.setup()
        first = self.ran()
        self.setup()
        self.assertEqual(self.ran(), first)
        self.assertTrue((self.paths.toolkit / "generated" / "dwds").is_symlink())

    def test_failing_toolkit_script_raises(self):
        with self.assertRaisesRegex(SetupError, "setup.sh"):
            self.setup(DWDS_TEST_FAIL="1")
        self.assertFalse((self.paths.toolkit / "games" / "dwds").exists())

    def test_incomplete_checkout_is_named_before_anything_runs(self):
        self.script.unlink()
        with self.assertRaisesRegex(SetupError, "toolkit/scripts/setup.sh"):
            self.setup()
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
