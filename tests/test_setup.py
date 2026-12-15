import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.gitworld import FILE_PROTOCOL, PATCHED, World, git
from tools.patches import PatchError, apply_series
from tools.paths import Paths
from tools.setup_cmd import (
    SetupError,
    check_pins,
    link_work_dirs,
    patch_series,
    run_setup,
    sync_submodules,
)


class TempCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()


class PatchSeriesTest(TempCase):
    def test_patch_series_puts_port_patch_first_then_own_sorted(self):
        paths = Paths(self.tmp)
        paths.own_patches.mkdir(parents=True)
        for name in ("0002-b.patch", "0001-a.patch", ".gitkeep", "notas.txt"):
            (paths.own_patches / name).write_text("")
        names = [p.name for p in patch_series(paths)]
        self.assertEqual(names, ["ps2recomp-dwds.patch", "0001-a.patch", "0002-b.patch"])

    def test_patch_series_without_own_patches_is_just_the_port_patch(self):
        self.assertEqual(patch_series(Paths(self.tmp)), [Paths(self.tmp).port_patch])


class LinkWorkDirsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.paths = Paths(self.tmp)
        self.paths.toolkit.mkdir(parents=True)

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


class WorldCase(TempCase):
    def setUp(self):
        super().setUp()
        allow = mock.patch.dict(os.environ, FILE_PROTOCOL)
        allow.start()
        self.addCleanup(allow.stop)
        self.world = World(self.tmp)
        self.paths = self.world.paths

    def toolkit_file(self):
        return (self.paths.toolkit / "a.txt").read_text()


class CheckPinsTest(WorldCase):
    def test_check_pins_accepts_equal_commits(self):
        check_pins(self.paths)

    def test_check_pins_refuses_different_commits_showing_both(self):
        latest = self.world.publish_toolkit_commit()
        git(self.paths.toolkit, "checkout", "-q", latest)
        with self.assertRaises(SetupError) as raised:
            check_pins(self.paths)
        self.assertIn(self.world.first, str(raised.exception))
        self.assertIn(latest, str(raised.exception))


class SyncSubmodulesTest(WorldCase):
    def test_fresh_clone_gets_both_submodules(self):
        clone = self.tmp / "clone"
        git(self.tmp, "clone", "-q", str(self.world.project), str(clone))
        paths = Paths(clone)
        self.assertFalse((paths.toolkit / "a.txt").exists())
        sync_submodules(paths)
        self.assertTrue((paths.toolkit / "a.txt").is_file())
        self.assertTrue(paths.port_patch.is_file())

    def test_unchanged_pin_leaves_patched_tree_alone(self):
        apply_series(self.paths.toolkit, patch_series(self.paths), self.paths.patch_stamp)
        sync_submodules(self.paths)
        self.assertEqual(self.toolkit_file(), PATCHED)
        self.assertTrue(self.paths.patch_stamp.is_file())

    def test_new_pin_moves_a_patched_toolkit(self):
        apply_series(self.paths.toolkit, patch_series(self.paths), self.paths.patch_stamp)
        latest = self.world.publish_toolkit_commit()
        self.world.pin_toolkit(latest)
        sync_submodules(self.paths)
        self.assertEqual(self.world.toolkit_head(), latest)
        self.assertFalse(self.paths.patch_stamp.exists())

    def test_new_pin_does_not_run_over_a_loose_edit(self):
        apply_series(self.paths.toolkit, patch_series(self.paths), self.paths.patch_stamp)
        (self.paths.toolkit / "a.txt").write_text("edição em andamento\n")
        self.world.pin_toolkit(self.world.publish_toolkit_commit())
        with self.assertRaises(PatchError):
            sync_submodules(self.paths)
        self.assertEqual(self.toolkit_file(), "edição em andamento\n")
        self.assertEqual(self.world.toolkit_head(), self.world.first)

    def test_new_pin_with_force_discards_the_loose_edit(self):
        apply_series(self.paths.toolkit, patch_series(self.paths), self.paths.patch_stamp)
        (self.paths.toolkit / "a.txt").write_text("edição em andamento\n")
        latest = self.world.publish_toolkit_commit()
        self.world.pin_toolkit(latest)
        sync_submodules(self.paths, force=True)
        self.assertEqual(self.world.toolkit_head(), latest)


class RunSetupTest(WorldCase):
    def setUp(self):
        super().setUp()
        self.bash = shutil.which("bash")

    def setup(self, **extra):
        run_setup(self.paths, {**os.environ, **extra}, self.bash)

    def test_setup_patches_builds_and_links(self):
        self.setup()
        self.assertEqual(self.toolkit_file(), PATCHED)
        ran = (self.paths.toolkit / "build" / "tools" / "ran").read_text().split("\n")
        self.assertEqual(ran[0], "--native-only")
        self.assertEqual(ran[1], os.path.dirname(self.bash))
        self.assertTrue((self.paths.toolkit / "games" / "dwds").is_symlink())
        self.assertTrue(self.paths.patch_stamp.is_file())

    def test_setup_twice_keeps_the_same_result(self):
        self.setup()
        before = self.paths.patch_stamp.read_text()
        self.setup()
        self.assertEqual(self.toolkit_file(), PATCHED)
        self.assertEqual(self.paths.patch_stamp.read_text(), before)

    def test_own_patches_are_applied_after_the_port_patch(self):
        apply_series(self.paths.toolkit, patch_series(self.paths), self.paths.patch_stamp)
        (self.paths.toolkit / "a.txt").write_text(PATCHED + "linha nossa\n")
        own = git(self.paths.toolkit, "diff")
        git(self.paths.toolkit, "checkout", "--", ".")
        (self.paths.own_patches / "0001-nossa.patch").write_text(own + "\n")
        self.setup()
        self.assertEqual(self.toolkit_file(), PATCHED + "linha nossa\n")

    def test_pin_mismatch_stops_before_touching_the_toolkit(self):
        latest = self.world.publish_toolkit_commit()
        self.world.pin_toolkit(latest)
        with self.assertRaises(SetupError):
            self.setup()
        self.assertFalse(self.paths.patch_stamp.exists())
        self.assertFalse((self.paths.toolkit / "build" / "tools" / "ran").exists())

    def test_failing_toolkit_script_raises(self):
        with self.assertRaisesRegex(SetupError, "setup.sh"):
            self.setup(DWDS_TEST_FAIL="1")

    def test_setup_leaves_project_status_clean(self):
        git(
            self.world.project,
            "config",
            "-f",
            ".gitmodules",
            "submodule.thirdparty/ps2-web-recomp.ignore",
            "dirty",
        )
        git(self.world.project, "add", ".gitmodules")
        git(
            self.world.project,
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-q",
            "-m",
            "ignore",
        )
        self.setup()
        self.assertEqual(git(self.world.project, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
