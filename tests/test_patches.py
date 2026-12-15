import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.gitworld import git_env
from tools.patches import PatchError, apply_series, fingerprint, restore

BASE = "linha 1\nlinha 2\nlinha 3\n"
WITH_P1 = "linha 1\nlinha 2\nlinha 3\nlinha do p1\n"
WITH_P1_P2 = "linha 1\nlinha 2\nlinha 3\nlinha do p1 mudada pelo p2\n"


class PatchesTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.repo = self.tmp / "toolkit"
        self.patches = self.tmp / "patches"
        self.stamp = self.tmp / "build" / "toolkit-patches.stamp"
        self.repo.mkdir()
        self.patches.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "a.txt").write_text(BASE)
        (self.repo / ".gitignore").write_text("/build/\n")
        self.commit("base")
        self.p1 = self.make_patch(
            "0001-p1.patch", lambda: (self.repo / "a.txt").write_text(WITH_P1)
        )
        self.p2 = self.make_patch(
            "0002-p2.patch", lambda: (self.repo / "a.txt").write_text(WITH_P1_P2)
        )
        self.restore()
        self.new_file = self.make_patch(
            "0003-novo.patch", lambda: (self.repo / "novo.txt").write_text("arquivo novo\n")
        )
        self.restore()
        self.broken = self.patches / "0002-quebrado.patch"
        self.broken.write_text(
            "diff --git a/a.txt b/a.txt\n--- a/a.txt\n+++ b/a.txt\n@@ -1,3 +1,3 @@\n"
            " nada disso\n-existe no\n+arquivo\n de verdade\n"
        )

    def git(self, *arguments):
        done = subprocess.run(
            ["git", "-C", str(self.repo), *arguments],
            capture_output=True,
            text=True,
            check=True,
            env=git_env(),
        )
        return done.stdout

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)

    def make_patch(self, name, mutate):
        mutate()
        self.git("add", "-N", ".")
        path = self.patches / name
        path.write_text(self.git("diff"))
        self.git("add", "-A")
        return path

    def restore(self):
        self.git("reset", "-q", "--hard", "HEAD")
        self.git("clean", "-fdq")

    def content(self):
        return (self.repo / "a.txt").read_text()

    def test_applies_series_in_order_and_writes_stamp(self):
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp))
        self.assertEqual(self.content(), WITH_P1_P2)
        self.assertTrue(self.stamp.is_file())

    def test_second_run_is_a_noop(self):
        self.assertTrue(apply_series(self.repo, [self.p1], self.stamp))
        self.assertFalse(apply_series(self.repo, [self.p1], self.stamp))
        self.assertEqual(self.content(), WITH_P1)

    def test_new_patch_in_series_reapplies_everything(self):
        apply_series(self.repo, [self.p1], self.stamp)
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp))
        self.assertEqual(self.content(), WITH_P1_P2)

    def test_patch_removed_from_series_is_undone(self):
        apply_series(self.repo, [self.p1, self.p2], self.stamp)
        self.assertTrue(apply_series(self.repo, [self.p1], self.stamp))
        self.assertEqual(self.content(), WITH_P1)

    def test_patch_that_creates_a_file_can_be_reapplied(self):
        apply_series(self.repo, [self.new_file], self.stamp)
        self.assertTrue(apply_series(self.repo, [self.new_file, self.p1], self.stamp))
        self.assertEqual((self.repo / "novo.txt").read_text(), "arquivo novo\n")
        self.assertEqual(self.content(), WITH_P1)

    def test_file_created_by_a_dropped_patch_is_removed(self):
        apply_series(self.repo, [self.new_file], self.stamp)
        apply_series(self.repo, [self.p1], self.stamp)
        self.assertFalse((self.repo / "novo.txt").exists())

    def test_patch_changing_lines_added_by_an_earlier_patch(self):
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp))
        self.assertIn("mudada pelo p2", self.content())

    def test_failing_patch_raises_naming_it_and_leaves_no_stamp(self):
        with self.assertRaisesRegex(PatchError, "0002-quebrado.patch"):
            apply_series(self.repo, [self.p1, self.broken], self.stamp)
        self.assertFalse(self.stamp.exists())

    def test_series_can_be_applied_after_a_failed_attempt(self):
        with self.assertRaises(PatchError):
            apply_series(self.repo, [self.p1, self.broken], self.stamp)
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp))
        self.assertEqual(self.content(), WITH_P1_P2)

    def test_unexported_edit_blocks_reapply(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text("edição em andamento\n")
        with self.assertRaisesRegex(PatchError, "git.*diff"):
            apply_series(self.repo, [self.p1, self.p2], self.stamp)
        self.assertEqual(self.content(), "edição em andamento\n")

    def test_untracked_new_file_also_blocks_reapply(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "rascunho.cpp").write_text("int x;\n")
        with self.assertRaisesRegex(PatchError, "--force"):
            apply_series(self.repo, [self.p1, self.p2], self.stamp)
        self.assertTrue((self.repo / "rascunho.cpp").exists())

    def test_staged_edit_also_blocks_reapply(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text("edição já no índice\n")
        self.git("add", "-A")
        with self.assertRaises(PatchError):
            apply_series(self.repo, [self.p1, self.p2], self.stamp)
        self.assertEqual(self.content(), "edição já no índice\n")

    def test_edit_in_progress_is_kept_while_series_is_unchanged(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text("edição em andamento\n")
        self.assertFalse(apply_series(self.repo, [self.p1], self.stamp))
        self.assertEqual(self.content(), "edição em andamento\n")

    def test_force_discards_edit_and_reapplies(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text("edição em andamento\n")
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp, force=True))
        self.assertEqual(self.content(), WITH_P1_P2)

    def test_ignored_files_survive_reapply(self):
        apply_series(self.repo, [self.p1], self.stamp)
        kept = self.repo / "build" / "tools" / "eerecomp"
        kept.parent.mkdir(parents=True)
        kept.write_text("binário")
        self.assertTrue(apply_series(self.repo, [self.p1, self.p2], self.stamp))
        self.assertEqual(kept.read_text(), "binário")

    def test_restored_tree_on_a_new_commit_reapplies_without_force(self):
        apply_series(self.repo, [self.new_file], self.stamp)
        self.restore()
        (self.repo / "outro.txt").write_text("commit novo do upstream\n")
        self.commit("upstream")
        self.assertTrue(apply_series(self.repo, [self.new_file], self.stamp))
        self.assertTrue((self.repo / "novo.txt").exists())
        self.assertTrue((self.repo / "outro.txt").exists())

    def test_edit_is_not_wiped_when_the_stamp_is_gone(self):
        apply_series(self.repo, [self.p1], self.stamp)
        self.stamp.unlink()
        (self.repo / "a.txt").write_text("edição em andamento\n")
        (self.repo / "rascunho.cpp").write_text("int x;\n")
        with self.assertRaisesRegex(PatchError, "--force"):
            apply_series(self.repo, [self.p1], self.stamp)
        self.assertEqual(self.content(), "edição em andamento\n")
        self.assertTrue((self.repo / "rascunho.cpp").exists())

    def test_rework_after_a_failed_patch_is_not_wiped(self):
        with self.assertRaises(PatchError):
            apply_series(self.repo, [self.p1, self.broken], self.stamp)
        (self.repo / "a.txt").write_text("refeito à mão\n")
        with self.assertRaisesRegex(PatchError, "--force"):
            apply_series(self.repo, [self.p1, self.broken], self.stamp)
        self.assertEqual(self.content(), "refeito à mão\n")

    def test_failed_patch_leaves_the_tree_as_upstream(self):
        with self.assertRaises(PatchError):
            apply_series(self.repo, [self.p1, self.broken], self.stamp)
        self.assertEqual(self.content(), BASE)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_applied_series_without_a_stamp_asks_for_force(self):
        apply_series(self.repo, [self.p1], self.stamp)
        self.stamp.unlink()
        with self.assertRaisesRegex(PatchError, "--force"):
            apply_series(self.repo, [self.p1], self.stamp)
        self.assertEqual(self.content(), WITH_P1)
        self.assertTrue(apply_series(self.repo, [self.p1], self.stamp, force=True))
        self.assertEqual(self.content(), WITH_P1)

    def test_force_discards_an_experiment_even_when_the_series_did_not_change(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text("experimento\n")
        self.assertTrue(apply_series(self.repo, [self.p1], self.stamp, force=True))
        self.assertEqual(self.content(), WITH_P1)

    def test_tree_restored_by_hand_is_patched_again(self):
        apply_series(self.repo, [self.p1], self.stamp)
        self.restore()
        self.assertTrue(apply_series(self.repo, [self.p1], self.stamp))
        self.assertEqual(self.content(), WITH_P1)

    def test_refusal_names_the_files_in_the_way(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "rascunho.cpp").write_text("int x;\n")
        with self.assertRaisesRegex(PatchError, "rascunho.cpp"):
            apply_series(self.repo, [self.p1, self.p2], self.stamp)

    def test_folder_inside_another_repository_is_never_reset(self):
        inner = self.repo / "thirdparty" / "toolkit"
        inner.mkdir(parents=True)
        (inner / "b.txt").write_text("arquivo do projeto\n")
        self.commit("projeto")
        (self.repo / "a.txt").write_text("trabalho sem commit do projeto\n")
        with self.assertRaisesRegex(PatchError, "submódulo"):
            restore(inner, self.stamp, force=True)
        self.assertEqual(self.content(), "trabalho sem commit do projeto\n")

    def test_applying_creates_no_commit(self):
        before = self.git("rev-parse", "HEAD")
        apply_series(self.repo, [self.p1, self.p2], self.stamp)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        self.assertEqual(self.git("rev-list", "--count", "HEAD").strip(), "1")

    def test_exported_diff_holds_only_the_new_edit(self):
        apply_series(self.repo, [self.p1], self.stamp)
        (self.repo / "a.txt").write_text(WITH_P1_P2)
        exported = self.git("diff")
        self.assertEqual(exported, self.p2.read_text())

    def test_fingerprint_changes_with_head_content_and_order(self):
        base = fingerprint("abc", [self.p1, self.p2])
        self.assertEqual(base, fingerprint("abc", [self.p1, self.p2]))
        self.assertNotEqual(base, fingerprint("abd", [self.p1, self.p2]))
        self.assertNotEqual(base, fingerprint("abc", [self.p2, self.p1]))
        self.assertNotEqual(base, fingerprint("abc", [self.p1]))
        self.p2.write_text(self.p2.read_text() + "\n")
        self.assertNotEqual(base, fingerprint("abc", [self.p1, self.p2]))


if __name__ == "__main__":
    unittest.main()
