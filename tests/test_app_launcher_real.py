import hashlib
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import tempfile
import time
import unicodedata
import unittest
from pathlib import Path

from tests.isobuilder import build_iso
from tools import play
from tools.launcher import sources as sources_of
from tools.launcher import up_to_date
from tools.paths import Paths
from tools.run_cmd import ASPECTS, CARD_BYTES, SCALES, run_argv, run_env
from tools.settings import Settings

PATHS = Paths.discover()
BUILT = PATHS.launcher_source.is_file() and up_to_date(PATHS)
ELF = b"executavel sintetico" * 200
CNF = b"BOOT2 = cdrom0:\\SLUS_215.98;1\r\nVER = 1.00\r\nVMODE = NTSC\r\n"
GAME_NAME = "SLUS_215.98"
CARD = b"s" * CARD_BYTES
TITLE = "Nome de Teste"
KEY_NAMES = {
    "up": "↑",
    "left": "←",
    "down": "↓",
    "right": "→",
    "enter": "Enter ⏎",
    "backspace": "Backspace ⌫",
    "ctrl": "Control",
    "tab": "Tab",
}

EERECOMP = """#!/bin/sh
here=$(dirname "$0")
echo "eerecomp $*" >> "$here/calls"
[ -e "$here/talkative" ] && head -c 20000 /dev/zero
[ -e "$here/fail-eerecomp" ] && { echo "eerecomp quebrou"; exit 1; }
while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
mkdir -p "$out"
for n in 1 2 3 4 5 6; do echo "unit $n" > "$out/unit_000$n.cpp"; done
echo table > "$out/table.cpp"
echo header > "$out/units.hpp"
"""
VURECOMP = """#!/bin/sh
here=$(dirname "$0")
echo "vurecomp $*" >> "$here/calls"
[ -e "$here/fail-vurecomp" ] && exit 1
echo vu > "$4/vu1_table.cpp"
"""
CLANG = """#!/bin/sh
here=$(dirname "$0")
echo "clang $*" >> "$here/calls"
for last in "$@"; do :; done
while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; [ "$1" = -c ] && in=$2; shift; done
[ -e "$here/slow" ] && { echo $$ >> "$here/pids"; exec sleep 60; }
case "$in" in *unit_0003.cpp) [ -e "$here/fail-clang" ] && { echo "clang quebrou"; exit 1; };; esac
cp "$in" "$out"
"""
LLD = """#!/bin/sh
here=$(dirname "$0")
echo "lld $*" >> "$here/calls"
[ -e "$here/fail-ld64.lld" ] && exit 1
while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done
echo biblioteca > "$out"
"""
GAME = """#!/bin/sh
here=$(dirname "$0")
echo "$@" > "$here/game-arguments"
echo x >> "$here/launches"
[ -e "$here/slow-game" ] && sleep 1
env > "$here/game-environment"
[ -e "$here/output" ] && cat "$here/output"
[ -e "$here/crash" ] && kill -SEGV $$
[ -e "$here/code" ] && exit $(cat "$here/code")
exit 0
"""


def composed(text):
    return unicodedata.normalize("NFC", text)


@unittest.skipUnless(
    BUILT, "o launcher não está compilado ou está desatualizado: rode ./dwds build"
)
class AppCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.contents = self.tmp / "App de “Teste”.app" / "Contents"
        self.data = self.tmp / "Dados do usuário" / "dwds-recomp"
        self.helpers = self.contents / "Helpers"
        self.conversion = self.contents / "Resources" / "conversion"
        self.helpers.mkdir(parents=True)
        self.conversion.mkdir(parents=True)
        self.recipe()
        for name in ("entries.txt", "probes.txt", "vu1-programs.txt", "libSystem.tbd"):
            (self.conversion / name).write_text("1234\n" if name == "entries.txt" else "")
        self.program(self.helpers / "eerecomp", EERECOMP)
        self.program(self.helpers / "vurecomp", VURECOMP)
        self.program(self.helpers / "clang", CLANG)
        self.program(self.helpers / "ld64.lld", LLD)
        self.program(self.contents / "MacOS" / "dwds-game", GAME)
        self.iso = self.disc({"SYSTEM.CNF": CNF, GAME_NAME: ELF})

    def recipe(self, fingerprint="aaaa", space=1):
        recipe = {
            "fingerprint": fingerprint,
            "compile": ["-O3", "-w"],
            "link": ["-dylib"],
            "space": space,
            "disc": {
                "name": GAME_NAME,
                "boot": "cdrom0:\\SLUS_215.98;1",
                "sha1": hashlib.sha1(ELF).hexdigest(),
            },
        }
        (self.conversion / "recipe.json").write_text(json.dumps(recipe))

    def program(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def disc(self, files, name='jogos “do” dono/Edição "especial".iso'):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(build_iso(files))
        return path

    def argv(self, command, *extra):
        argv = [str(PATHS.launcher), "--app-command", command]
        argv += ["--contents", str(self.contents), "--data", str(self.data)]
        return [*argv, "--title", TITLE, *map(str, extra)]

    def command(self, command, *extra, code=0):
        done = subprocess.run(
            self.argv(command, *extra),
            capture_output=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
        self.assertEqual(done.returncode, code, done.stderr)
        return [json.loads(line) for line in composed(done.stdout).splitlines()]

    def convert(self, iso=None):
        return self.command("convert", "--iso", iso or self.iso)

    def calls(self):
        file = self.helpers / "calls"
        return composed(file.read_text()).splitlines() if file.exists() else []

    def forget_calls(self):
        (self.helpers / "calls").unlink()

    def code_folders(self):
        folder = self.data / "code"
        return sorted(item.name for item in folder.iterdir()) if folder.is_dir() else []


class DiscTest(AppCase):
    def verdict(self, iso):
        return self.command("check-disc", "--iso", iso)[0]

    def test_supported_disc_is_accepted(self):
        self.assertEqual(self.verdict(self.iso), {"ok": True, "notice": ""})

    def test_boot_line_without_spaces_and_in_lowercase_is_accepted(self):
        cnf = b"boot2=cdrom0:\\slus_215.98;1\n"
        self.assertTrue(self.verdict(self.disc({"SYSTEM.CNF": cnf, GAME_NAME: ELF}))["ok"])

    def test_other_discs_get_the_same_notice_as_in_the_run(self):
        wrong = (
            {"SYSTEM.CNF": b"BOOT2 = cdrom0:\\SLES_123.45;1\r\n", GAME_NAME: ELF},
            {"SYSTEM.CNF": b"BOOT = cdrom:\\SLUS_000.01;1\r\n", GAME_NAME: ELF},
            {"SYSTEM.CNF": CNF, GAME_NAME: b"outro executavel"},
            {"SYSTEM.CNF": CNF},
            {"OTHER.BIN": b"x"},
        )
        for files in wrong:
            with self.subTest(files=sorted(files)):
                self.assertEqual(
                    self.verdict(self.disc(files)), {"ok": False, "notice": play.WRONG}
                )

    def test_files_that_are_not_discs_are_refused(self):
        whole = self.iso.read_bytes()
        broken = self.tmp / "quebrada.iso"
        for content in (b"", b"texto", whole[: 17 * 2048], whole[: 19 * 2048], whole[:-2048]):
            with self.subTest(size=len(content)):
                broken.write_bytes(content)
                self.assertEqual(self.verdict(broken), {"ok": False, "notice": play.WRONG})

    def test_directory_records_with_nonsense_sizes_do_not_break_the_reading(self):
        whole = bytearray(self.iso.read_bytes())
        broken = self.tmp / "estranha.iso"
        accepted, refused = {"ok": True, "notice": ""}, {"ok": False, "notice": play.WRONG}
        for offset, expected in (
            (16 * 2048 + 156 + 10, refused),
            (18 * 2048 + 2, accepted),
            (18 * 2048 + 68 + 10, refused),
        ):
            with self.subTest(offset=offset):
                changed = bytearray(whole)
                changed[offset : offset + 4] = b"\xff\xff\xff\xff"
                broken.write_bytes(changed)
                self.assertEqual(self.verdict(broken), expected)

    def test_missing_and_unreadable_files_get_their_own_notices(self):
        self.assertEqual(self.verdict(self.tmp / "sumiu.iso")["notice"], play.MISSING)
        self.assertEqual(self.verdict(self.tmp)["notice"], play.MISSING)
        self.assertEqual(self.verdict("")["notice"], play.PICK)
        self.iso.chmod(0)
        self.addCleanup(self.iso.chmod, 0o644)
        self.assertEqual(self.verdict(self.iso)["notice"], play.UNREADABLE)


class PreferencesTest(AppCase):
    def loaded(self, text=None):
        if text is not None:
            self.data.mkdir(parents=True, exist_ok=True)
            (self.data / "settings.json").write_text(text, encoding="utf-8")
        return self.command("preferences")[0]

    def defaults(self, **changes):
        found = Settings()
        fields = {
            "res": found.res,
            "aspect": found.aspect,
            "fullscreen": found.fullscreen,
            "volume": found.volume,
            "iso": "",
        }
        return {**fields, **changes}

    def test_first_time_has_the_same_defaults_as_the_run(self):
        self.assertEqual(self.loaded(), self.defaults())
        self.assertFalse(self.data.exists())

    def test_stored_choices_come_back(self):
        stored = self.defaults(res=1440, aspect="21:9", fullscreen=True, volume=35, iso="/a/é.iso")
        self.assertEqual(self.loaded(json.dumps(stored)), stored)

    def test_bad_file_gives_the_defaults(self):
        for text in ("", "{res: 1080", "[1080]", "null", '"1080"'):
            with self.subTest(text=text):
                self.assertEqual(self.loaded(text), self.defaults())

    def test_bad_field_goes_back_to_its_default_and_the_others_are_kept(self):
        good = self.defaults(res=720, aspect="4:3", fullscreen=True, volume=60, iso="/x.iso")
        bad = {
            "res": (900, "1080", True, None, 1080.5),
            "aspect": ("16:10", 43, None),
            "fullscreen": (1, "sim", None),
            "volume": (-1, 101, "80", True, None, 50.5),
            "iso": (1, None),
        }
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    found = self.loaded(json.dumps({**good, field: value}))
                    self.assertEqual(found, {**good, field: self.defaults()[field]})


class PlanTest(AppCase):
    def test_game_gets_the_same_options_as_in_the_run(self):
        paths = Paths(self.tmp)
        for res in SCALES:
            for aspect in ASPECTS:
                for fullscreen in (False, True):
                    with self.subTest(res=res, aspect=aspect, fullscreen=fullscreen):
                        choice = {"res": res, "aspect": aspect, "volume": 35}
                        choice.update(fullscreen=fullscreen, iso=str(self.iso))
                        self.data.mkdir(parents=True, exist_ok=True)
                        (self.data / "settings.json").write_text(json.dumps(choice))
                        plan = self.command("plan")[0]
                        env = run_env(paths, aspect, res, 35, {})
                        env["PS2_WINDOW_TITLE"] = TITLE
                        env["PS2_STATE_DIR"] = str(self.data / "states")
                        env["PS2_GAME_LIB"] = str(self.data / "code" / "aaaa" / "libgame.dylib")
                        self.assertEqual(plan["env"], env)
                        argv = run_argv(paths, fullscreen, [])
                        argv[0] = str(self.contents / "MacOS" / "dwds-game")
                        argv[1] = str(self.data / "game" / GAME_NAME)
                        argv[3] = str(self.data / "game" / "disc.iso")
                        argv[6] = str(self.data / "save" / "dwds.ps2")
                        self.assertEqual(plan["argv"], argv)


class ConvertTest(AppCase):
    def failure(self, text):
        answer = self.convert()[-1]
        self.assertEqual(set(answer), {"error"})
        self.assertIn(text, answer["error"])
        self.assertEqual(self.code_folders(), [])

    def test_first_time_makes_the_library_with_the_tools_of_the_app(self):
        answers = self.convert()
        library = self.data / "code" / "aaaa" / "libgame.dylib"
        self.assertEqual(answers[-1], {"library": str(library)})
        self.assertEqual(library.read_text(), "biblioteca\n")
        self.assertEqual(self.code_folders(), ["aaaa"])
        self.assertEqual((self.data / "game" / GAME_NAME).read_bytes(), ELF)
        tools = [call.split()[0] for call in self.calls()]
        self.assertEqual(tools[:2], ["eerecomp", "vurecomp"])
        self.assertEqual(tools[2:-1], ["clang"] * 8)
        self.assertEqual(tools[-1], "lld")

    def test_progress_goes_from_the_start_to_the_end(self):
        steps = [answer for answer in self.convert() if "total" in answer]
        self.assertEqual(steps[0]["done"], 0)
        self.assertEqual(steps[-1]["done"], steps[-1]["total"])
        done = [step["done"] for step in steps if step["total"] == steps[-1]["total"]]
        self.assertEqual(done, sorted(done))
        self.assertEqual(len(done), steps[-1]["total"])

    def test_flags_and_lists_of_the_recipe_reach_the_tools(self):
        self.convert()
        calls = self.calls()
        self.assertIn(f"--entries {self.conversion}/entries.txt", calls[0])
        self.assertIn(f"--probes {self.conversion}/probes.txt", calls[0])
        self.assertIn(f"--programs {self.conversion}/vu1-programs.txt", calls[1])
        clang = next(call for call in calls if call.startswith("clang"))
        self.assertIn("clang -O3 -w", clang)
        self.assertIn(f"-I {self.conversion}/include -I {self.conversion}/runtime", clang)
        self.assertIn("lld -dylib", calls[-1])
        self.assertTrue(calls[-1].endswith(f"{self.conversion}/libSystem.tbd"))

    def test_second_time_runs_nothing(self):
        self.convert()
        self.forget_calls()
        answers = self.convert()
        self.assertEqual(len(answers), 1)
        self.assertIn("library", answers[0])
        self.assertEqual(self.calls(), [])

    def test_new_version_of_the_conversion_replaces_the_old_one(self):
        self.convert()
        self.recipe(fingerprint="bbbb")
        self.assertTrue(self.convert()[-1]["library"].endswith("/bbbb/libgame.dylib"))
        self.assertEqual(self.code_folders(), ["bbbb"])

    def test_damaged_library_is_made_again(self):
        library = Path(self.convert()[-1]["library"])
        for damage in (b"", b"bibliotecb\n", b"biblioteca\nmais"):
            with self.subTest(damage=damage):
                library.write_bytes(damage)
                self.convert()
                self.assertEqual(library.read_text(), "biblioteca\n")

    def test_tool_that_fails_leaves_nothing_behind_and_a_log(self):
        for tool in ("eerecomp", "vurecomp", "clang", "ld64.lld"):
            with self.subTest(tool=tool):
                flag = self.helpers / f"fail-{tool}"
                flag.touch()
                self.failure(tool)
                log = (self.data / "logs" / "conversion.log").read_text()
                self.assertIn(f"falhou: {tool}", log)
                if tool == "clang":
                    self.assertIn("clang quebrou", log)
                    self.assertIn("unit_0003.cpp", log)
                flag.unlink()
        self.assertIn("library", self.convert()[-1])

    def test_old_library_stays_when_the_new_conversion_fails(self):
        self.convert()
        self.recipe(fingerprint="bbbb")
        (self.helpers / "fail-clang").touch()
        self.assertIn("error", self.convert()[-1])
        self.assertEqual(self.code_folders(), ["aaaa"])

    def test_missing_tool_is_an_error_and_not_a_crash(self):
        (self.helpers / "clang").unlink()
        self.failure("clang")

    def test_leftovers_of_an_interrupted_conversion_are_removed(self):
        left = self.data / "code" / ".work-123" / "code"
        left.mkdir(parents=True)
        (left / "unit_0001.cpp").write_text("velho")
        self.convert()
        self.assertEqual(self.code_folders(), ["aaaa"])

    def test_without_room_on_the_disk_nothing_starts(self):
        self.recipe(space=10**17)
        self.failure("espaço")
        self.assertEqual(self.calls(), [])

    def test_failure_before_the_tools_is_in_the_log_too(self):
        self.recipe(space=2**60)
        answer = self.convert()[-1]["error"]
        self.assertIn(answer, (self.data / "logs" / "conversion.log").read_text())

    def test_log_that_cannot_grow_does_not_break_the_app(self):
        for name in ("talkative", "fail-clang"):
            (self.helpers / name).touch()

        def limit():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (10_000, 10_000))

        done = subprocess.run(
            self.argv("convert", "--iso", self.iso),
            check=False,
            capture_output=True,
            encoding="utf-8",
            preexec_fn=limit,
            restore_signals=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("error", json.loads(done.stdout.splitlines()[-1]))

    def test_folder_that_cannot_be_written_is_an_error(self):
        self.data.mkdir(parents=True)
        self.data.chmod(0o500)
        self.addCleanup(self.data.chmod, 0o755)
        self.assertIn("error", self.convert()[-1])

    def test_wrong_disc_is_not_converted(self):
        answers = self.convert(self.disc({"OTHER.BIN": b"x"}, "errada.iso"))
        self.assertEqual(answers, [{"error": play.WRONG}])
        self.assertFalse(self.data.exists())

    def test_stopping_in_the_middle_leaves_no_process_and_no_folder(self):
        (self.helpers / "slow").touch()
        process = subprocess.Popen(
            self.argv("convert", "--iso", self.iso), stdout=subprocess.PIPE, text=True
        )
        self.addCleanup(process.stdout.close)
        pids = self.helpers / "pids"
        limit = time.monotonic() + 20
        while not (pids.exists() and pids.read_text().strip()) and time.monotonic() < limit:
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=20)
        self.assertEqual(json.loads(output.splitlines()[-1]), {"cancelled": True})
        self.assertEqual(self.code_folders(), [])
        for pid in pids.read_text().split():
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pid), 0)


class PlayTest(AppCase):
    def choose(self, iso=None):
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "settings.json").write_text(json.dumps({"iso": str(iso or self.iso)}))

    def play(self, output="", **files):
        game = self.contents / "MacOS"
        (game / "output").write_text(output)
        for name, text in files.items():
            (game / name).write_text(text)
        self.choose()
        answers = self.command("play")
        for name in files:
            (game / name).unlink()
        return answers[-1]

    def test_game_opens_with_everything_it_needs_in_place(self):
        self.assertEqual(self.play(), {"ended": "normal", "reason": ""})
        game = self.data / "game"
        self.assertEqual(composed(os.readlink(game / "disc.iso")), str(self.iso))
        self.assertEqual((game / "entries.txt").read_text(), "1234\n")
        self.assertTrue((game / "vu1").is_dir())
        self.assertTrue((self.data / "save").is_dir())
        self.assertTrue((self.data / "states").is_dir())
        arguments = (self.contents / "MacOS" / "game-arguments").read_text()
        self.assertIn("--window", arguments)
        environment = composed((self.contents / "MacOS" / "game-environment").read_text())
        self.assertIn(f"PS2_GAME_LIB={self.data}/code/aaaa/libgame.dylib", environment)

    def test_what_the_game_learned_and_the_save_are_kept(self):
        self.play()
        (self.data / "game" / "entries.txt").write_text("1234\n5678\n")
        (self.data / "save" / "dwds.ps2").write_bytes(CARD)
        self.recipe(fingerprint="bbbb")
        self.play()
        self.assertEqual((self.data / "game" / "entries.txt").read_text(), "1234\n5678\n")
        self.assertEqual((self.data / "save" / "dwds.ps2").read_bytes(), CARD)

    def test_image_that_moved_is_followed(self):
        self.play()
        moved = self.iso.with_name("mudou.iso")
        self.iso.rename(moved)
        self.iso = moved
        self.assertEqual(self.play()["ended"], "normal")
        link = os.readlink(self.data / "game" / "disc.iso")
        self.assertEqual(composed(link), str(moved))

    def launches(self):
        file = self.contents / "MacOS" / "launches"
        return len(file.read_text().splitlines()) if file.exists() else 0

    def test_damaged_program_is_written_again_without_converting(self):
        self.play()
        self.forget_calls()
        (self.data / "game" / GAME_NAME).write_bytes(b"")
        self.assertEqual(self.play()["ended"], "normal")
        self.assertEqual((self.data / "game" / GAME_NAME).read_bytes(), ELF)
        self.assertEqual(self.calls(), [])

    def test_image_kept_inside_the_data_folder_is_never_removed(self):
        self.play()
        inside = self.data / "game" / "disc.iso"
        inside.unlink()
        inside.write_bytes(self.iso.read_bytes())
        self.assertIn("disc.iso", self.play()["error"])
        self.assertEqual(self.launches(), 1)
        self.assertEqual(inside.read_bytes(), self.iso.read_bytes())
        outside, self.iso = self.iso, inside
        self.assertEqual(self.play()["ended"], "normal")
        self.assertFalse(inside.is_symlink())
        self.assertEqual(inside.read_bytes(), outside.read_bytes())

    def test_choosing_the_link_of_the_data_folder_keeps_it_pointing_to_the_image(self):
        self.play()
        outside, self.iso = self.iso, self.data / "game" / "disc.iso"
        self.assertEqual(self.play()["ended"], "normal")
        self.assertEqual(composed(os.readlink(self.iso)), str(outside))

    def test_card_of_another_size_stops_before_the_game(self):
        card = self.data / "save" / "dwds.ps2"
        card.parent.mkdir(parents=True)
        card.write_bytes(CARD * 2)
        self.assertIn("8 MB", self.play()["error"])
        self.assertEqual(self.launches(), 0)
        self.assertEqual(card.stat().st_size, 2 * CARD_BYTES)
        card.write_bytes(b"")
        self.assertEqual(self.play()["ended"], "normal")

    def test_save_that_was_not_written_is_told(self):
        answer = self.play("[ee] halted: window closed\n[mc] not saved: /x/dwds.ps2\n")
        self.assertEqual(answer, {"ended": "unsaved", "reason": ""})

    def test_ways_of_closing_the_game_are_not_errors(self):
        for reason in ("window closed", "quit shortcut", "Exit", "frame limit reached"):
            with self.subTest(reason=reason):
                answer = self.play(f"[gpu] Apple\n[ee] halted: {reason}\n")
                self.assertEqual(answer, {"ended": "normal", "reason": reason})

    def test_game_that_stops_by_itself_is_an_error(self):
        reason = "deadlock: every thread waits and no event is pending"
        answer = self.play(f"[ee] halted: {reason}\n[ee] halted: window closed\n")
        self.assertEqual(answer, {"ended": "error", "reason": reason})

    def test_game_that_crashes_or_fails_is_an_error(self):
        self.assertEqual(self.play(crash="")["ended"], "error")
        self.assertEqual(self.play(code="1")["ended"], "error")

    def test_library_the_game_cannot_load_is_thrown_away(self):
        self.assertEqual(self.play(code="3")["ended"], "damaged")
        self.assertEqual(self.code_folders(), [])
        self.assertEqual(self.play()["ended"], "normal")

    def test_logs_of_the_previous_runs_are_kept_up_to_a_limit(self):
        self.play("primeira\n")
        self.play("segunda\n")
        logs = self.data / "logs"
        self.assertEqual((logs / "last-run.log").read_text(), "segunda\n")
        self.assertEqual([f.read_text() for f in (logs / "runs").iterdir()], ["primeira\n"])
        for number in range(30):
            (logs / "runs" / f"2020-01-01-0000{number:02}.log").write_text("x")
        self.play("terceira\n")
        kept = sorted(file.name for file in (logs / "runs").iterdir())
        self.assertEqual(len(kept), 20)
        self.assertNotIn("2020-01-01-000000.log", kept)

    def test_output_that_is_not_text_does_not_break_the_reading(self):
        game = self.contents / "MacOS"
        self.choose()
        (game / "output").write_bytes(b"\xff\xfe\n[ee] halted: bad entry\n")
        self.assertEqual(self.command("play")[-1], {"ended": "error", "reason": "bad entry"})


class ScreenTest(AppCase):
    def test_every_screen_can_be_drawn_without_a_window(self):
        for screen in (
            "launcher",
            "controls",
            "damaged",
            "progress",
            "update",
            "failure",
            "stopped",
            "unsaved",
        ):
            with self.subTest(screen=screen):
                picture = self.tmp / f"{screen}.png"
                self.command("snapshot", "--screen", screen, "--out", picture)
                self.assertEqual(picture.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(int.from_bytes(picture.read_bytes()[16:20], "big") % 520, 0)


class ControlsTest(AppCase):
    def setUp(self):
        super().setUp()
        self.window = (PATHS.root / "toolkit" / "host" / "window.cpp").read_text()
        self.controls = (PATHS.root / "toolkit" / "host" / "controls.cpp").read_text()
        self.told = self.command("controls")[0]

    def words(self, start):
        block = self.controls.split(start, 1)[1].split("};", 1)[0]
        return re.findall(r'"([^"]*)"', block)

    def shown(self, key):
        return KEY_NAMES.get(key, key.upper())

    def test_screen_tells_the_keys_the_game_answers_to(self):
        controls = self.words("kControlNames[kControls] = {")
        keys = self.words("kDefaultKeys[kControls] = {")
        self.assertEqual(len(controls), 24)
        self.assertEqual(len(keys), 24)
        expected = {name: self.shown(key) for name, key in zip(controls, keys) if key}
        self.assertEqual(self.told["keys"], expected)

    def test_shortcuts_are_the_ones_the_game_opens_with(self):
        plan = self.command("plan")[0]
        quit_keys = [self.shown(key) for key in plan["env"]["PS2_QUIT_KEYS"].split("+")]
        expected = {
            "Fechar o jogo": " + ".join(quit_keys),
            "Tela cheia": "F11",
            "Mostrar os controles durante o jogo": self.shown(plan["env"]["PS2_HELP_KEY"]),
        }
        self.assertEqual(self.told["shortcuts"], expected)
        self.assertIn("Command + F11", self.told["note"])
        self.assertIn("SDL_SCANCODE_F11", self.window)


@unittest.skipUnless(shutil.which("swiftc"), "falta o swiftc")
class ControllerTest(AppCase):
    @classmethod
    def setUpClass(cls):
        holder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        cls.controller = Path(holder.name) / "controller"
        sources = [file for file in sources_of(PATHS) if file.name != "main.swift"]
        main = PATHS.root / "tests" / "launcher_app" / "main.swift"
        compiled = subprocess.run(
            ["swiftc", "-swift-version", "5", "-o", cls.controller, main, *sources],
            check=False,
            capture_output=True,
            text=True,
        )
        if compiled.returncode != 0:
            raise AssertionError(compiled.stderr)

    def drive(self, scenario):
        done = subprocess.run(
            [self.controller, scenario, self.contents, self.data],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return composed(done.stdout).splitlines()

    def test_save_folder_is_created_and_opened(self):
        for scenario in ("app-saves", "run-saves"):
            with self.subTest(scenario=scenario):
                shutil.rmtree(self.data, ignore_errors=True)
                self.assertEqual(self.drive(scenario), [f"open {self.data / 'save'}"])
                self.assertTrue((self.data / "save").is_dir())

    def test_save_that_exists_comes_selected(self):
        card = self.data / "save" / "dwds.ps2"
        card.parent.mkdir(parents=True)
        card.write_bytes(b"save")
        for scenario in ("app-saves", "run-saves"):
            with self.subTest(scenario=scenario):
                self.assertEqual(self.drive(scenario), [f"select {card}"])
                self.assertEqual(card.read_bytes(), b"save")

    def test_save_folder_that_cannot_be_created_is_told(self):
        self.data.mkdir(parents=True)
        (self.data / "save").write_text("um arquivo no lugar da pasta")
        for scenario in ("app-saves", "run-saves"):
            with self.subTest(scenario=scenario):
                self.assertEqual(self.drive(scenario), ["report"])

    def test_reading_the_controls_keeps_the_choices_of_the_window(self):
        for scenario in ("app-controls", "run-controls"):
            with self.subTest(scenario=scenario):
                self.assertEqual(self.drive(scenario), ["volume 35"])

    def test_impatient_clicks_open_a_single_game(self):
        self.data.mkdir(parents=True)
        (self.data / "settings.json").write_text(json.dumps({"iso": str(self.iso)}))
        (self.helpers / "fail-clang").touch()
        game = self.contents / "MacOS"
        (game / "slow-game").touch()
        self.drive("impatient")
        self.assertEqual((game / "launches").read_text().splitlines(), ["x"])


class CommandTest(AppCase):
    def test_bad_commands_are_refused(self):
        for extra in (["dance"], ["convert", "--wat", "1"], ["convert", "--iso"]):
            with self.subTest(extra=extra):
                argv = [str(PATHS.launcher), "--app-command", *extra]
                done = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=60)
                self.assertEqual(done.returncode, 2)
                self.assertTrue(done.stderr.startswith("dwds-launcher: "))

    def test_without_the_package_around_it_the_options_are_required(self):
        done = subprocess.run(
            [str(PATHS.launcher)], capture_output=True, text=True, check=False, timeout=60
        )
        self.assertEqual(done.returncode, 2)
        self.assertIn("--res", done.stderr)


if __name__ == "__main__":
    unittest.main()
