import contextlib
import io
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.errors import DwdsError
from tools.paths import Paths
from tools.smoke import evaluate, run_smoke, smoke_argv

GOOD_LOG = "boot\n[ee] halted: frame limit reached\n"
DISTINCT = [str(i) for i in range(12)]


class EvaluateTest(unittest.TestCase):
    def test_passes_on_clean_log_with_distinct_frames(self):
        self.assertEqual(evaluate(GOOD_LOG, DISTINCT), [])

    def test_other_halt_reason_fails(self):
        log = "[ee] halted: missing code at 0x00123456 (ra 0x00100000)\n"
        problems = evaluate(log, ["a", "b"] * 6)
        self.assertTrue(any("frame limit" in p for p in problems))
        self.assertTrue(any("missing code" in p for p in problems))

    def test_log_without_any_halt_line_fails(self):
        self.assertTrue(any("frame limit" in p for p in evaluate("boot\n", DISTINCT)))

    def test_unhandled_syscall_fails(self):
        problems = evaluate(GOOD_LOG + "[sys] unhandled syscall 0x7F from 0x00100000\n", DISTINCT)
        self.assertEqual(len(problems), 1)
        self.assertIn("0x7F", problems[0])

    def test_missing_iop_function_fails(self):
        problems = evaluate(GOOD_LOG + "[iop] missing sysclib #99 called from 0x1234\n", DISTINCT)
        self.assertEqual(len(problems), 1)
        self.assertIn("sysclib #99", problems[0])

    def test_identical_frames_fail(self):
        self.assertEqual(len(evaluate(GOOD_LOG, ["same"] * 12)), 1)

    def test_too_few_frames_fail(self):
        self.assertEqual(len(evaluate(GOOD_LOG, ["a", "b"])), 1)

    def test_one_frame_short_of_the_schedule_is_tolerated(self):
        self.assertEqual(evaluate(GOOD_LOG, DISTINCT[:11]), [])

    def test_expected_frame_count_follows_the_run_length(self):
        self.assertEqual(evaluate(GOOD_LOG, ["a", "b", "c"], frames=1200, every=300), [])


class SmokeCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.paths = Paths(self.tmp / "project")
        self.iso = self.tmp / "Digimon World - Data Squad.iso"
        self.iso.write_bytes(b"x")


class SmokeArgvTest(SmokeCase):
    def test_argv_presses_start_then_cross_every_300(self):
        argv = smoke_argv(self.paths, frames=1200, every=300)
        presses = [argv[i + 1] for i, a in enumerate(argv) if a == "--press"]
        self.assertEqual(presses, ["300:start", "600:cross", "900:cross"])
        self.assertNotIn("--window", argv)

    def test_argv_runs_the_game_from_the_linked_image_for_3600_frames(self):
        argv = smoke_argv(self.paths)
        self.assertEqual(
            argv[:4], [str(self.paths.exe), str(self.paths.elf), "--disc", str(self.paths.iso_link)]
        )
        self.assertEqual(argv[argv.index("--frames") + 1], "3600")
        self.assertEqual(argv[argv.index("--frame-every") + 1], "300")
        self.assertEqual(argv[argv.index("--frames-dir") + 1], str(self.paths.smoke_dir / "frames"))
        self.assertEqual(argv[argv.index("--memcard") + 1], str(self.paths.smoke_dir / "smoke.ps2"))
        self.assertEqual(argv.count("--press"), 11)


class RunSmokeTest(SmokeCase):
    def setUp(self):
        super().setUp()
        self.log = GOOD_LOG
        self.same_frames = False
        self.output = io.StringIO()

    def install(self):
        for path in (self.paths.exe, self.paths.elf):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")

    def never(self, argv, **kwargs):
        self.fail(f"não devia executar {argv}")

    def game(self, argv, **kwargs):
        frames = Path(argv[argv.index("--frames-dir") + 1])
        self.assertTrue(frames.is_dir())
        for index in range(1, 13):
            shade = 0 if self.same_frames else index
            data = b"P6\n1 1\n255\n" + struct.pack("BBB", shade, shade, shade)
            (frames / f"frame_{index * 300:05d}.ppm").write_bytes(data)
        kwargs["stdout"].write(self.log)
        return subprocess.CompletedProcess(argv, 0)

    def smoke(self):
        with contextlib.redirect_stdout(self.output):
            return run_smoke(self.paths, self.iso, {"PATH": "/usr/bin"}, run=self.game)

    def test_smoke_before_build_says_which_command_to_run(self):
        with self.assertRaisesRegex(DwdsError, "dwds build"):
            run_smoke(self.paths, self.iso, {}, run=self.never)

    def test_clean_run_passes_and_leaves_log_and_pngs(self):
        self.install()
        self.assertEqual(self.smoke(), 0)
        self.assertIn("smoke ok", self.output.getvalue())
        self.assertEqual((self.paths.smoke_dir / "smoke.log").read_text(), GOOD_LOG)
        pngs = sorted(p.name for p in (self.paths.smoke_dir / "png").iterdir())
        self.assertEqual(len(pngs), 12)
        self.assertEqual(pngs[0], "frame_00300.png")

    def test_game_that_stops_early_fails_and_says_why(self):
        self.install()
        self.log = "[ee] halted: missing code at 0x00123456 (ra 0x00100000)\n"
        self.assertEqual(self.smoke(), 1)
        self.assertIn("missing code at 0x00123456", self.output.getvalue())

    def test_frozen_picture_fails(self):
        self.install()
        self.same_frames = True
        self.assertEqual(self.smoke(), 1)

    def test_old_results_are_cleared_before_the_run(self):
        self.install()
        stale = self.paths.smoke_dir / "frames" / "frame_99999.ppm"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"velho")
        self.smoke()
        self.assertFalse(stale.exists())

    def test_image_is_linked_for_the_game(self):
        self.install()
        self.smoke()
        self.assertEqual(self.paths.iso_link.resolve(), self.iso.resolve())


if __name__ == "__main__":
    unittest.main()
