import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.errors import DwdsError
from tools.paths import Paths
from tools.regen import (
    RegenError,
    ensure_iso_link,
    explore_argv,
    fold_new_entries,
    normalize_token,
    read_entries,
    run_regen,
    seed_entries,
    translate_argvs,
)

SPACED = "Digimon World - Data Squad.iso"
BASH = "/opt/homebrew/bin/bash"


class RegenCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.paths = Paths(self.tmp / "project")
        self.paths.toolkit.mkdir(parents=True)
        self.iso = self.tmp / SPACED
        self.iso.write_bytes(b"x")

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def install_tools(self):
        self.write(self.paths.eerecomp, "")
        self.write(self.paths.vurecomp, "")


class EntriesTest(RegenCase):
    def test_normalize_token(self):
        self.assertEqual(normalize_token("0x001C9420"), "1c9420")
        self.assertEqual(normalize_token("1C9420"), "1c9420")
        self.assertEqual(normalize_token("title:0010ABCD"), "title:10abcd")

    def test_normalize_token_refuses_what_is_not_an_address(self):
        with self.assertRaisesRegex(RegenError, "banana"):
            normalize_token("banana")

    def test_read_entries_of_missing_file_is_empty(self):
        self.assertEqual(read_entries(self.tmp / "nao-existe.txt"), set())

    def test_read_entries_normalizes_and_dedupes(self):
        self.write(self.tmp / "e.txt", "0x1C9420\n1c9420\n\n200000\n")
        self.assertEqual(read_entries(self.tmp / "e.txt"), {"1c9420", "200000"})

    def test_seed_entries_merges_port_own_and_existing(self):
        self.write(self.paths.port_entries, "1c9420\n")
        self.write(self.paths.own_entries, "200000\n")
        self.write(self.paths.entries, "0x300000\n1C9420\n")
        seed_entries(self.paths)
        self.assertEqual(self.paths.entries.read_text().split(), ["1c9420", "200000", "300000"])

    def test_seed_entries_creates_the_file_even_with_no_seed(self):
        seed_entries(self.paths)
        self.assertEqual(self.paths.entries.read_text(), "")

    def test_fold_new_entries_keeps_only_what_port_lacks(self):
        self.write(self.paths.port_entries, "1c9420\n")
        self.write(self.paths.entries, "1c9420\n300000\n200000\n")
        self.assertEqual(fold_new_entries(self.paths), 2)
        self.assertEqual(self.paths.own_entries.read_text().split(), ["200000", "300000"])

    def test_fold_new_entries_with_nothing_new_leaves_an_empty_file(self):
        self.write(self.paths.port_entries, "1c9420\n")
        self.write(self.paths.entries, "1c9420\n")
        self.assertEqual(fold_new_entries(self.paths), 0)
        self.assertEqual(self.paths.own_entries.read_text(), "")


class IsoLinkTest(RegenCase):
    def test_iso_link_points_to_image_with_spaces_in_name(self):
        ensure_iso_link(self.paths, self.iso)
        self.assertTrue(self.paths.iso_link.is_symlink())
        self.assertEqual(self.paths.iso_link.resolve(), self.iso.resolve())

    def test_iso_link_is_kept_when_already_right(self):
        ensure_iso_link(self.paths, self.iso)
        ensure_iso_link(self.paths, self.iso)
        self.assertEqual(self.paths.iso_link.resolve(), self.iso.resolve())

    def test_iso_link_is_replaced_when_stale(self):
        other = self.tmp / "outra.iso"
        other.write_bytes(b"y")
        ensure_iso_link(self.paths, other)
        ensure_iso_link(self.paths, self.iso)
        self.assertEqual(self.paths.iso_link.resolve(), self.iso.resolve())

    def test_broken_link_is_replaced(self):
        self.paths.game_data.mkdir(parents=True)
        self.paths.iso_link.symlink_to(self.tmp / "sumiu.iso")
        ensure_iso_link(self.paths, self.iso)
        self.assertEqual(self.paths.iso_link.read_bytes(), b"x")

    def test_real_file_in_the_link_place_is_refused(self):
        self.write(self.paths.iso_link, "não é link")
        with self.assertRaisesRegex(RegenError, "disc.iso"):
            ensure_iso_link(self.paths, self.iso)


class ArgvTest(RegenCase):
    def test_explore_argv_passes_image_as_one_argument(self):
        argv = explore_argv(self.paths, self.iso, BASH, ["--frames", "600"])
        script = str(self.paths.toolkit / "scripts" / "port.sh")
        self.assertEqual(
            argv[:6], [BASH, script, "dwds", str(self.iso), "--native-only", "--quick"]
        )
        self.assertEqual(argv[6:], ["--frames", "600"])

    def test_translate_extracts_executable_when_missing(self):
        argvs = translate_argvs(self.paths, self.iso)
        disc_py = str(self.paths.toolkit / "scripts" / "disc.py")
        self.assertEqual(
            argvs[0],
            [sys.executable, "-I", disc_py, "extract", str(self.iso), str(self.paths.disc_dir)]
            + ["SYSTEM.CNF", "SLUS_215.98"],
        )

    def test_translate_does_not_extract_when_executable_is_there(self):
        self.write(self.paths.elf, "elf")
        argvs = translate_argvs(self.paths, self.iso)
        self.assertEqual(argvs[0][0], str(self.paths.eerecomp))

    def test_translate_uses_entries_port_probes_and_generated_folder(self):
        self.write(self.paths.elf, "elf")
        self.assertEqual(
            translate_argvs(self.paths, self.iso)[0],
            [str(self.paths.eerecomp), str(self.paths.elf), "--entries", str(self.paths.entries)]
            + ["--probes", str(self.paths.port_probes), "--out", str(self.paths.generated)],
        )

    def test_translate_skips_vurecomp_without_programs(self):
        self.write(self.paths.elf, "elf")
        self.paths.vu1.mkdir(parents=True)
        self.assertEqual(len(translate_argvs(self.paths, self.iso)), 1)

    def test_translate_runs_vurecomp_when_programs_exist(self):
        self.write(self.paths.elf, "elf")
        self.write(self.paths.vu1 / "0a1b2c3d.bin", "")
        self.assertEqual(
            translate_argvs(self.paths, self.iso)[-1],
            [str(self.paths.vurecomp), str(self.paths.vu1), str(self.paths.generated)],
        )


class RunRegenTest(RegenCase):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.failing = None
        self.output = io.StringIO()
        quiet = contextlib.redirect_stdout(self.output)
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def never(self, argv, **kwargs):
        self.fail(f"não devia executar {argv}")

    def fake(self, argv, **kwargs):
        name = (
            Path(argv[1]).name
            if argv[0] in (BASH, sys.executable) and len(argv) > 2
            else Path(argv[0]).name
        )
        name = "disc.py" if "disc.py" in " ".join(argv[:3]) else name
        self.calls.append((name, kwargs))
        if name == "port.sh":
            with self.paths.entries.open("a") as entries:
                entries.write("0x00200000\n")
            self.write(self.paths.vu1 / "0a1b2c3d.bin", "")
        if name == "disc.py":
            self.write(self.paths.elf, "elf")
        code = 1 if name == self.failing else 0
        return subprocess.CompletedProcess(
            argv, code, stdout="95 unidades\n", stderr="erro do teste\n"
        )

    def regen(self, explore):
        run_regen(self.paths, self.iso, explore, [], {"PATH": "/usr/bin"}, BASH, run=self.fake)

    def names(self):
        return [name for name, _ in self.calls]

    def test_regen_before_setup_says_which_command_to_run(self):
        with self.assertRaisesRegex(DwdsError, "dwds setup"):
            run_regen(self.paths, self.iso, False, [], {}, BASH, run=self.never)

    def test_plain_regen_extracts_and_translates_without_exploring(self):
        self.install_tools()
        self.regen(explore=False)
        self.assertEqual(self.names(), ["disc.py", "eerecomp"])

    def test_explore_runs_port_sh_first_then_translates_with_what_it_found(self):
        self.install_tools()
        self.write(self.paths.port_entries, "1c9420\n")
        self.regen(explore=True)
        self.assertEqual(self.names(), ["port.sh", "disc.py", "eerecomp", "vurecomp"])
        self.assertEqual(self.paths.entries.read_text().split(), ["1c9420", "200000"])
        self.assertEqual(self.paths.own_entries.read_text().split(), ["200000"])
        self.assertIn("endereços que o port não tinha: 1", self.output.getvalue())

    def test_explore_runs_inside_the_toolkit_with_bash_first_and_limited_jobs(self):
        self.install_tools()
        self.regen(explore=True)
        kwargs = self.calls[0][1]
        self.assertEqual(kwargs["cwd"], str(self.paths.toolkit))
        self.assertEqual(kwargs["env"]["PATH"].split(":")[0], "/opt/homebrew/bin")
        self.assertGreaterEqual(int(kwargs["env"]["PS2_NINJA_JOBS"]), 1)

    def test_jobs_already_in_the_environment_are_respected(self):
        self.install_tools()
        run_regen(
            self.paths,
            self.iso,
            True,
            [],
            {"PATH": "/usr/bin", "PS2_NINJA_JOBS": "2"},
            BASH,
            run=self.fake,
        )
        self.assertEqual(self.calls[0][1]["env"]["PS2_NINJA_JOBS"], "2")

    def test_image_and_seeds_are_in_place_before_anything_runs(self):
        self.install_tools()
        self.write(self.paths.port_entries, "1c9420\n")
        seen = {}

        def spy(argv, **kwargs):
            seen.setdefault("link", self.paths.iso_link.resolve())
            seen.setdefault("entries", self.paths.entries.read_text())
            return self.fake(argv, **kwargs)

        run_regen(self.paths, self.iso, True, [], {"PATH": "/usr/bin"}, BASH, run=spy)
        self.assertEqual(seen["link"], self.iso.resolve())
        self.assertEqual(seen["entries"], "1c9420\n")

    def test_failed_exploration_stops_the_regen(self):
        self.install_tools()
        self.failing = "port.sh"
        with self.assertRaisesRegex(RegenError, "port.sh"):
            self.regen(explore=True)
        self.assertEqual(self.names(), ["port.sh"])

    def test_failed_translation_shows_the_tool_and_its_output(self):
        self.install_tools()
        self.failing = "eerecomp"
        with self.assertRaisesRegex(RegenError, "eerecomp(.|\n)*erro do teste"):
            self.regen(explore=False)


if __name__ == "__main__":
    unittest.main()
