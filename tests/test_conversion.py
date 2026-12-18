import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import conversion
from tools.conversion import compile_flags, fingerprint, link_flags, write_recipe
from tools.paths import Paths
from tools.toolchain import MACOS_MINIMUM

REAL = Paths.discover()
INPUTS = (
    "toolkit/recomp/codegen.cpp",
    "toolkit/runtime/include/ps2/cpu.hpp",
    "launcher/conversion/include/cstdint",
    "launcher/conversion/libSystem.tbd",
    "config/entries.txt",
    "config/probes.txt",
    "config/vu1-programs.txt",
)


class ConversionCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        for name in INPUTS:
            file = self.paths.root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(f"{name}\n")


class FlagsTest(unittest.TestCase):
    def test_code_is_compiled_without_anything_from_the_machine(self):
        flags = compile_flags()
        for flag in ("--no-default-config", "-nostdinc", "-nostdinc++", "-fno-stack-protector"):
            with self.subTest(flag=flag):
                self.assertIn(flag, flags)
        self.assertIn(f"arm64-apple-macos{MACOS_MINIMUM}", flags)
        self.assertIn("-O3", flags)

    def test_library_is_made_for_the_oldest_macos(self):
        flags = link_flags()
        at = flags.index("-platform_version")
        self.assertEqual(flags[at : at + 4], ["-platform_version", "macos", "13.3", "13.3"])
        self.assertIn("-dylib", flags)


class FingerprintTest(ConversionCase):
    def test_is_the_same_while_nothing_changes(self):
        first = fingerprint(self.paths)
        self.assertRegex(first, r"^[0-9a-f]{16}$")
        os.utime(self.paths.root / INPUTS[0], (1, 1))
        self.assertEqual(fingerprint(self.paths), first)

    def test_any_change_in_what_makes_the_code_changes_it(self):
        seen = {fingerprint(self.paths)}
        for name in INPUTS:
            (self.paths.root / name).write_text("outro\n")
            seen.add(fingerprint(self.paths))
        (self.paths.root / "toolkit/recomp/codegen.cpp").rename(
            self.paths.root / "toolkit/recomp/other.cpp"
        )
        seen.add(fingerprint(self.paths))
        with mock.patch.object(conversion, "LLVM", mock.Mock(version="99.0.0")):
            seen.add(fingerprint(self.paths))
        with mock.patch.object(conversion, "compile_flags", lambda: ["-O0"]):
            seen.add(fingerprint(self.paths))
        self.assertEqual(len(seen), len(INPUTS) + 4)

    def test_files_the_system_leaves_behind_do_not_count(self):
        first = fingerprint(self.paths)
        (self.paths.root / "toolkit/recomp/.DS_Store").write_text("x")
        self.assertEqual(fingerprint(self.paths), first)


class RecipeTest(ConversionCase):
    def test_holds_everything_the_app_needs(self):
        target = self.paths.root / "pacote"
        write_recipe(self.paths, target)
        recipe = json.loads((target / "recipe.json").read_text())
        self.assertEqual(
            recipe,
            {
                "fingerprint": fingerprint(self.paths),
                "compile": compile_flags(),
                "link": link_flags(),
                "space": 200 * 1024 * 1024,
                "disc": {
                    "name": "SLUS_215.98",
                    "boot": "cdrom0:\\SLUS_215.98;1",
                    "sha1": "ad54eb85d167093ed3b765108735189b301eea64",
                },
            },
        )
        files = sorted(
            file.relative_to(target).as_posix() for file in target.rglob("*") if file.is_file()
        )
        self.assertEqual(
            files,
            [
                "entries.txt",
                "include/cstdint",
                "libSystem.tbd",
                "probes.txt",
                "recipe.json",
                "runtime/ps2/cpu.hpp",
                "vu1-programs.txt",
            ],
        )

    def test_has_no_path_of_the_machine_that_made_it(self):
        target = self.paths.root / "pacote"
        write_recipe(self.paths, target)
        self.assertNotIn(str(self.paths.root), (target / "recipe.json").read_text())


@unittest.skipUnless(
    (REAL.generated / "table.cpp").is_file() and shutil.which("clang++"),
    "falta o C++ gerado do jogo (./dwds regen --explore) ou o clang++",
)
class RealCodeTest(unittest.TestCase):
    def test_generated_code_compiles_with_only_the_headers_of_the_recipe(self):
        with tempfile.TemporaryDirectory() as holder:
            target = Path(holder) / "conversion"
            write_recipe(REAL, target)
            for name in ("table.cpp", "vu1_table.cpp", "unit_005E.cpp"):
                with self.subTest(unit=name):
                    argv = ["clang++", *compile_flags(), "-O0", "-fsyntax-only"]
                    argv += ["-I", str(target / "include"), "-I", str(target / "runtime")]
                    argv += ["-I", str(REAL.generated), str(REAL.generated / name)]
                    done = subprocess.run(argv, capture_output=True, text=True, check=False, env={})
                    self.assertEqual(done.returncode, 0, done.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
