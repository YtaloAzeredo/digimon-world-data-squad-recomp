import contextlib
import io
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tools.errors import DwdsError
from tools.paths import Paths
from tools.run_cmd import (
    ASPECTS,
    CARD_BYTES,
    DEFAULT_ASPECT,
    DEFAULT_RES,
    SCALES,
    learn_summary,
    prepare_learning,
    reduced_resolution,
    run_argv,
    run_env,
    run_game,
    speed_summary,
    stop_reason,
    window_size,
)

LEARN_LINE = (
    "[learn] 3 entry points and 7 VU1 programs this build lacks were written to x, "
    "port.sh translates them on its next run\n"
)
SPEED_LOG = (
    "[speed] 60.0 fps  CPU 80%  GPU 30%  idle emu 20% vu 50% gs 60%  RAM 900 MB  audio 40 ms\n"
    "[speed] 48.0 fps  CPU 99%  GPU 30%  idle emu 0% vu 5% gs 60%  RAM 900 MB  audio 40 ms"
    "  vu1 interpreted 120/s\n"
)


class RunCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.paths = Paths(self.tmp / "project")
        self.iso = self.tmp / "Jogo de PS2 - Disco 1.iso"
        self.iso.write_bytes(b"x")


class SettingsTest(RunCase):
    def test_supported_choices_and_defaults(self):
        self.assertEqual(ASPECTS, ("4:3", "16:9", "21:9"))
        self.assertEqual(SCALES, {480: 1, 720: 2, 1080: 3, 1440: 4, 2160: 5})
        self.assertEqual((DEFAULT_ASPECT, DEFAULT_RES), ("16:9", 1080))

    def test_window_size(self):
        self.assertEqual(window_size("16:9", 1080), (1920, 1080))
        self.assertEqual(window_size("4:3", 480), (1280, 960))
        self.assertEqual(window_size("21:9", 1440), (3360, 1440))
        self.assertEqual(window_size("16:9", 720), (2560, 1440))

    def test_unsupported_aspect_or_resolution_is_refused(self):
        with self.assertRaisesRegex(DwdsError, "4:3, 16:9"):
            window_size("16:10", 1080)
        with self.assertRaisesRegex(DwdsError, "480"):
            window_size("16:9", 900)

    def test_env_for_default_settings(self):
        env = run_env(self.paths, DEFAULT_ASPECT, DEFAULT_RES, 100, {})
        self.assertEqual(
            (env["PS2_ASPECT"], env["PS2_SCALE"], env["PS2_WINDOW_SIZE"]),
            ("16:9", "3", "1920x1080"),
        )
        self.assertEqual(env["PS2_QUIT_KEYS"], "ctrl+q")
        self.assertEqual(env["PS2_QUIT_PAD"], "select+start")
        self.assertEqual(env["PS2_HELP_KEY"], "tab")
        self.assertEqual(env["PS2_STATE_DIR"], str(self.paths.states))
        self.assertEqual(env["PS2_WINDOW_TITLE"], "DWDS Recomp")
        self.assertEqual(env["PS2_TITLE_STATS"], "1")

    def test_env_for_720_lines(self):
        env = run_env(self.paths, "16:9", 720, 100, {})
        self.assertEqual((env["PS2_SCALE"], env["PS2_WINDOW_SIZE"]), ("2", "2560x1440"))

    def test_env_for_original_resolution_in_4_3(self):
        env = run_env(self.paths, "4:3", 480, 100, {})
        self.assertEqual(
            (env["PS2_ASPECT"], env["PS2_SCALE"], env["PS2_WINDOW_SIZE"]), ("4:3", "1", "1280x960")
        )

    def test_env_respects_quit_keys_already_set(self):
        base = {"PS2_QUIT_KEYS": "f10", "PS2_TITLE_STATS": "0"}
        env = run_env(self.paths, "16:9", 1080, 100, base)
        self.assertEqual(env["PS2_QUIT_KEYS"], "f10")
        self.assertEqual(env["PS2_TITLE_STATS"], "0")

    def test_env_keeps_what_was_already_there_and_does_not_change_it(self):
        base = {"PATH": "/usr/bin", "PS2_SCALE": "6"}
        env = run_env(self.paths, "16:9", 720, 100, base)
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertEqual(env["PS2_SCALE"], "2")
        self.assertEqual(base, {"PATH": "/usr/bin", "PS2_SCALE": "6"})

    def test_env_carries_the_chosen_volume(self):
        self.assertEqual(run_env(self.paths, "16:9", 720, 100, {})["PS2_VOLUME"], "100")
        self.assertEqual(run_env(self.paths, "16:9", 720, 35, {})["PS2_VOLUME"], "35")
        self.assertEqual(run_env(self.paths, "16:9", 720, 0, {})["PS2_VOLUME"], "0")

    def test_volume_already_in_the_environment_does_not_win_over_the_choice(self):
        env = run_env(self.paths, "16:9", 720, 80, {"PS2_VOLUME": "5"})
        self.assertEqual(env["PS2_VOLUME"], "80")

    def test_volume_out_of_range_is_refused(self):
        for volume in (-1, 101):
            with self.subTest(volume=volume), self.assertRaisesRegex(DwdsError, "0 a 100"):
                run_env(self.paths, "16:9", 720, volume, {})

    def test_argv(self):
        argv = run_argv(self.paths, True, ["--frames", "900"])
        self.assertEqual(
            argv[:7],
            [str(self.paths.exe), str(self.paths.elf), "--disc", str(self.paths.iso_link)]
            + ["--window", "--memcard", str(self.paths.memcard)],
        )
        self.assertEqual(argv[7:], ["--fullscreen", "--frames", "900"])

    def test_argv_without_fullscreen(self):
        self.assertNotIn("--fullscreen", run_argv(self.paths, False, []))


class LearningTest(RunCase):
    def test_prepare_learning_creates_entries_and_vu1_beside_image(self):
        prepare_learning(self.paths, self.iso)
        self.assertTrue(self.paths.entries.exists())
        self.assertTrue(self.paths.vu1.is_dir())
        self.assertEqual(self.paths.entries.parent, self.paths.iso_link.parent)
        self.assertEqual(self.paths.iso_link.resolve(), self.iso.resolve())

    def test_prepare_learning_keeps_entries_already_learned(self):
        self.paths.game_data.mkdir(parents=True)
        self.paths.entries.write_text("200000\n")
        prepare_learning(self.paths, self.iso)
        self.assertEqual(self.paths.entries.read_text().split(), ["200000"])

    def test_learn_summary(self):
        self.assertEqual(learn_summary("boot\n" + LEARN_LINE), (3, 7))
        self.assertIsNone(learn_summary("nada\n"))


class LogTest(RunCase):
    def test_speed_summary(self):
        s = speed_summary(SPEED_LOG)
        self.assertEqual(
            (s.samples, s.mean_fps, s.min_fps, s.max_vu1_interpreted), (2, 54.0, 48.0, 120)
        )

    def test_speed_summary_without_measurements_is_none(self):
        self.assertIsNone(speed_summary("[ee] halted: frame limit reached\n"))

    def test_stop_reason(self):
        self.assertEqual(
            stop_reason("x\n[ee] halted: missing code at 0x00123456 (ra 0x0)\n"),
            "missing code at 0x00123456 (ra 0x0)",
        )
        self.assertIsNone(stop_reason("x\n"))

    def test_resolution_reduced_by_the_video_card(self):
        line = "[gpu] PS2_SCALE=5 is more than this adapter can hold; using 3\n"
        self.assertEqual(reduced_resolution("boot\n" + line), 1080)
        self.assertIsNone(reduced_resolution("boot\n"))
        self.assertIsNone(reduced_resolution(line.replace("using 3", "using 9")))


class RunGameTest(RunCase):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.log = SPEED_LOG + LEARN_LINE + "[ee] halted: window closed\n"
        self.output = io.StringIO()

    def install(self):
        for path in (self.paths.exe, self.paths.elf):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")

    def never(self, argv, **kwargs):
        self.fail(f"não devia executar {argv}")

    def game(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        self.learning_ready = self.paths.entries.is_file() and self.paths.iso_link.is_symlink()
        self.states_ready = self.paths.states.is_dir()
        kwargs["stdout"].write(self.log)
        return subprocess.CompletedProcess(argv, 0)

    def play(self, aspect="16:9", res=1080, volume=100, runner=None):
        with contextlib.redirect_stdout(self.output):
            return run_game(
                self.paths,
                self.iso,
                aspect,
                res,
                False,
                volume,
                [],
                {"PATH": "/usr/bin"},
                run=runner or self.game,
            )

    def test_run_before_build_says_which_command_to_run(self):
        with self.assertRaisesRegex(DwdsError, "dwds build"):
            self.play(runner=self.never)

    def test_bad_setting_fails_before_the_game_opens(self):
        self.install()
        with self.assertRaisesRegex(DwdsError, "4:3, 16:9"):
            self.play(aspect="32:9", runner=self.never)

    def test_game_runs_with_learning_states_folder_and_window_settings(self):
        self.install()
        self.assertEqual(self.play(), 0)
        argv, kwargs = self.calls[0]
        self.assertIn("--window", argv)
        self.assertEqual(kwargs["env"]["PS2_WINDOW_SIZE"], "1920x1080")
        self.assertEqual(kwargs["env"]["PS2_VOLUME"], "100")
        self.assertTrue(self.learning_ready)
        self.assertTrue(self.states_ready)

    def test_card_of_another_size_stops_before_the_game(self):
        self.install()
        self.paths.memcard.parent.mkdir(parents=True, exist_ok=True)
        for size, accepted in ((16, False), (2 * CARD_BYTES, False), (0, True), (CARD_BYTES, True)):
            with self.subTest(size=size):
                self.paths.memcard.write_bytes(bytes(size))
                if accepted:
                    self.assertEqual(self.play(), 0)
                else:
                    with self.assertRaisesRegex(DwdsError, "8 MB"):
                        self.play(runner=self.never)
                self.assertEqual(self.paths.memcard.stat().st_size, size)

    def test_report_tells_when_the_last_save_was_not_written(self):
        self.install()
        self.log = "[ee] halted: window closed\n[mc] not saved: /x/dwds.ps2\n"
        self.play()
        self.assertIn("o último save não foi gravado", self.output.getvalue())

    def test_chosen_volume_reaches_the_game(self):
        self.install()
        self.play(volume=20)
        self.assertEqual(self.calls[0][1]["env"]["PS2_VOLUME"], "20")

    def test_report_tells_when_the_video_card_lowered_the_resolution(self):
        self.install()
        self.log = "[gpu] PS2_SCALE=5 is more than this adapter can hold; using 4\n" + SPEED_LOG
        self.play()
        self.assertIn("1440", self.output.getvalue())
        self.assertIn("placa de vídeo", self.output.getvalue())

    def test_report_says_nothing_about_resolution_when_it_was_kept(self):
        self.install()
        self.play()
        self.assertNotIn("placa de vídeo", self.output.getvalue())

    def test_output_goes_to_the_run_log(self):
        self.install()
        self.play()
        self.assertEqual(self.paths.run_log.read_text(), self.log)

    def test_report_tells_speed_and_what_was_learned(self):
        self.install()
        self.play()
        report = self.output.getvalue()
        self.assertIn("54.0", report)
        self.assertIn("48.0", report)
        self.assertIn("3 ", report)
        self.assertIn("7 ", report)
        self.assertIn("./dwds regen && ./dwds build", report)
        self.assertIn("window closed", report)

    def test_ctrl_c_in_the_terminal_still_reports_and_exits_130(self):
        self.install()

        def interrupted(argv, **kwargs):
            kwargs["stdout"].write(SPEED_LOG + LEARN_LINE)
            raise KeyboardInterrupt

        self.assertEqual(self.play(runner=interrupted), 130)
        self.assertIn("./dwds regen && ./dwds build", self.output.getvalue())

    def test_report_without_learning_does_not_ask_for_regen(self):
        self.install()
        self.log = SPEED_LOG
        self.play()
        self.assertNotIn("dwds regen", self.output.getvalue())

    def previous_session(self, text, moment):
        self.paths.run_log.parent.mkdir(parents=True, exist_ok=True)
        self.paths.run_log.write_text(text)
        os.utime(self.paths.run_log, (moment, moment))
        return time.strftime("%Y-%m-%d-%H%M%S", time.localtime(moment)) + ".log"

    def test_first_run_keeps_no_previous_log(self):
        self.install()
        self.play()
        kept = list(self.paths.run_logs.iterdir()) if self.paths.run_logs.is_dir() else []
        self.assertEqual(kept, [])

    def test_log_of_the_previous_session_is_kept_under_its_own_time(self):
        self.install()
        name = self.previous_session("sessão jogada\n", 1_700_000_000)
        self.play()
        self.assertEqual(self.paths.run_log.read_text(), self.log)
        self.assertEqual([p.name for p in self.paths.run_logs.iterdir()], [name])
        self.assertEqual((self.paths.run_logs / name).read_text(), "sessão jogada\n")

    def test_two_sessions_that_ended_in_the_same_second_are_both_kept(self):
        self.install()
        name = self.previous_session("segunda\n", 1_700_000_000)
        self.paths.run_logs.mkdir(parents=True)
        (self.paths.run_logs / name).write_text("primeira\n")
        self.play()
        kept = sorted(p.read_text() for p in self.paths.run_logs.iterdir())
        self.assertEqual(kept, ["primeira\n", "segunda\n"])

    def test_report_tells_where_the_previous_logs_are(self):
        self.install()
        self.play()
        self.assertIn(str(self.paths.run_logs), self.output.getvalue())


if __name__ == "__main__":
    unittest.main()
