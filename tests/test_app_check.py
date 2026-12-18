import contextlib
import io
import json
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.app_check import check_app
from tools.app_cmd import APP_NAME, disk_image
from tools.errors import DwdsError
from tools.paths import Paths


def picture(value):
    return b"P6\n1 1\n255\n" + struct.pack("BBB", value, 0, 0)


class CheckAppTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.image = self.paths.root / "Jogo de PS2 - Disco 1.iso"
        self.calls = []
        self.options = []
        self.answers = [{"done": 0, "total": 0}, {"done": 1, "total": 1}, {"library": "/d/lib"}]
        self.reason = "frame limit reached"
        self.frames = [picture(value) for value in range(12)]
        self.attach_code = 0
        self.paths.app_build.mkdir(parents=True)
        disk_image(self.paths).write_bytes(b"x")
        self.store(self.paths.smoke_dir / "frames")

    def store(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        for index, frame in enumerate(self.frames):
            (folder / f"frame_{index:05}.ppm").write_bytes(frame)

    def fake(self, argv, **options):
        self.calls.append(argv)
        self.options.append(options)
        if argv[0] == "hdiutil":
            if argv[1] == "attach":
                lists = Path(argv[argv.index("-mountpoint") + 1])
                lists = lists / f"{APP_NAME}.app/Contents/Resources/conversion"
                lists.mkdir(parents=True)
                (lists / "entries.txt").write_text("1c9420\n")
            return subprocess.CompletedProcess(argv, self.attach_code, "", "")
        if "--app-command" in argv:
            (Path(argv[argv.index("--data") + 1]) / "game").mkdir(parents=True)
            output = "".join(json.dumps(line) + "\n" for line in self.answers)
            return subprocess.CompletedProcess(argv, 0, output, "")
        self.store(Path(argv[argv.index("--frames-dir") + 1]))
        options["stdout"].write(f"[ee] halted: {self.reason}\n")
        return subprocess.CompletedProcess(argv, 0)

    def check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_app(self.paths, self.image, {"PATH": "/x"}, run=self.fake)
        return code, out.getvalue()

    def names(self):
        return [Path(argv[0]).name for argv in self.calls]

    def test_app_converts_the_disc_from_the_image_and_draws_the_same_frames(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("12 quadros idênticos", out)
        self.assertEqual(self.names(), ["hdiutil", "dwds-launcher", "dwds-game", "hdiutil"])
        attach, convert, game, detach = self.calls
        for option in ("-readonly", "-nobrowse", "-noautoopen"):
            self.assertIn(option, attach)
        volume = attach[attach.index("-mountpoint") + 1]
        self.assertTrue(convert[0].startswith(volume))
        self.assertTrue(game[0].startswith(volume))
        self.assertEqual(convert[convert.index("--iso") + 1], str(self.image))
        self.assertEqual(self.options[2]["env"]["PS2_GAME_LIB"], "/d/lib")
        self.assertNotIn("--window", game)
        self.assertEqual(detach[1], "detach")
        data = Path(convert[convert.index("--data") + 1])
        self.assertTrue((data / "game/entries.txt").is_file())
        self.assertTrue((data / "game/vu1").is_dir())

    def test_different_frame_is_a_failure(self):
        self.frames[5] = picture(200)
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("frame_00005", out)

    def test_conversion_that_fails_says_why_and_the_image_is_released(self):
        self.answers = [{"error": "clang falhou (código 1)."}]
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("clang falhou", out)
        self.assertEqual(self.names(), ["hdiutil", "dwds-launcher", "hdiutil"])

    def test_game_that_stops_early_is_a_failure(self):
        self.reason = "missing code at 0x00123456"
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("missing code", out)

    def test_without_the_frames_of_the_smoke_nothing_is_called_identical(self):
        for frame in (self.paths.smoke_dir / "frames").iterdir():
            frame.unlink()
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertNotIn("idênticos", out)
        self.assertIn("./dwds smoke", out)

    def test_app_older_than_the_code_is_not_approved(self):
        source = self.paths.toolkit / "runtime" / "src" / "system.cpp"
        source.parent.mkdir(parents=True)
        source.write_text("")
        os.utime(source, (4_000_000_000, 4_000_000_000))
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertNotIn("app ok", out)
        self.assertIn("conferência do app pulada", out)
        self.assertIn("./dwds app", out)

    def test_image_that_does_not_open_is_an_expected_error(self):
        self.attach_code = 1
        with self.assertRaisesRegex(DwdsError, "dmg"):
            self.check()


if __name__ == "__main__":
    unittest.main()
