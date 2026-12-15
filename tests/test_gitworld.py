import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.gitworld import World

SIGNING = "[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = /nonexistent/gpg\n"


class FixtureIsolationTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        config = self.tmp / "gitconfig"
        config.write_text(SIGNING)
        patcher = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_world_ignores_the_git_configuration_of_who_runs_the_tests(self):
        world = World(self.tmp / "world")
        self.assertEqual(world.toolkit_head(), world.first)

    def test_patch_tests_ignore_the_git_configuration_of_who_runs_the_tests(self):
        name = "tests.test_patches.PatchesTest.test_applying_creates_no_commit"
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromName(name).run(result)
        self.assertEqual((result.errors, result.failures), ([], []))


if __name__ == "__main__":
    unittest.main()
