import contextlib
import io
import os
import plistlib
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import app_cmd
from tools.app_cmd import APP_NAME, APP_VERSION, AppError, disk_image, info_plist, read_me, run_app
from tools.errors import DwdsError
from tools.paths import Paths
from tools.toolchain import LLVM, SDL2

ROOT = Path(__file__).resolve().parent.parent
LOADS = "Load command 9\n      cmd LC_BUILD_VERSION\n    minos {minimum}\n      sdk 26.0\n"
LIBRARIES = "{file}:\n\t{library} (compatibility version 1.0.0, current version 1.0.0)\n"


class AppCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.app = self.paths.app_build / "package" / f"{APP_NAME}.app"
        self.calls = []
        self.codes = {}
        self.damaged_in_image = False
        self.minimum = "13.3"
        self.library = "/usr/lib/libSystem.B.dylib"
        self.program = b"programa"
        for name in (
            "toolkit/third_party/wgpu-native/lib/libwgpu_native.a",
            "toolkit/LICENSE",
            "toolkit/runtime/src/ipu/NOTICE",
            "toolkit/runtime/include/ps2/cpu.hpp",
            "toolkit/recomp/eerecomp.cpp",
            "launcher/macos/main.swift",
            "launcher/macos/Disc.swift",
            "launcher/icon/main.swift",
            "launcher/licenses/wgpu-native.txt",
            "launcher/conversion/libSystem.tbd",
            "config/entries.txt",
            "config/probes.txt",
            "config/vu1-programs.txt",
            "LICENSE",
            "THIRD-PARTY-NOTICES.md",
            f"build/app/deps/{LLVM.label}/bin/clang",
            f"build/app/deps/{LLVM.label}/bin/ld64.lld",
            f"build/app/deps/{LLVM.label}/LICENSE.txt",
            f"build/app/deps/{SDL2.label}/LICENSE.txt",
        ):
            self.write(self.paths.root / name, name.encode())

    def write(self, path, content=b"x"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def fake(self, argv, **options):
        argv = [str(word) for word in argv]
        step = Path(argv[0]).name
        if step in ("cmake", "codesign", "hdiutil"):
            step = f"{step} {next(word for word in argv[1:] if word not in ('--force',))}"
        self.calls.append((step, argv, options))
        code = self.codes.get(step, 0)
        if step == "codesign --verify" and "volume" in argv[-1] and self.damaged_in_image:
            code = 1
        output = ""
        if code == 0:
            output = self.effect(step, argv) or ""
        return subprocess.CompletedProcess(argv, code, output, "")

    def effect(self, step, argv):
        if step == "cmake --build":
            folder = self.paths.app_build / "game"
            for name in ("dwds_game", "toolkit/eerecomp", "toolkit/vurecomp"):
                self.write(folder / name, self.program)
        elif step == "swiftc":
            self.write(Path(argv[argv.index("-o") + 1]), b"swift")
        elif step == "draw-icon":
            self.write(Path(argv[1]) / "icon_16x16.png")
        elif step in ("iconutil", "hdiutil create"):
            self.write(Path(argv[argv.index("-o") + 1] if "-o" in argv else argv[-1]))
        elif step == "otool":
            if argv[1] == "-l":
                return LOADS.format(minimum=self.minimum)
            return LIBRARIES.format(file=argv[-1], library=self.library)
        elif step == "lipo":
            return "arm64\n"
        return None

    def steps(self):
        return [step for step, _, _ in self.calls]

    def argvs(self, step):
        return [argv for found, argv, _ in self.calls if found == step]

    def build(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_app(self.paths, 4, {"PATH": "/x"}, run=self.fake)


class PackageTest(AppCase):
    def test_image_is_made_at_the_end_with_everything_in_place(self):
        image = self.build()
        self.assertEqual(image, disk_image(self.paths))
        self.assertTrue(image.is_file())
        self.assertEqual(
            self.steps()[-4:],
            ["hdiutil create", "hdiutil attach", "codesign --verify", "hdiutil detach"],
        )
        contents = self.app / "Contents"
        for name in (
            "Info.plist",
            "MacOS/dwds-launcher",
            "MacOS/dwds-game",
            "Helpers/eerecomp",
            "Helpers/vurecomp",
            "Helpers/clang",
            "Helpers/ld64.lld",
            "Resources/AppIcon.icns",
            "Resources/conversion/recipe.json",
            "Resources/conversion/runtime/ps2/cpu.hpp",
        ):
            with self.subTest(name=name):
                self.assertTrue((contents / name).is_file())
        for program in [*(contents / "MacOS").iterdir(), *(contents / "Helpers").iterdir()]:
            with self.subTest(program=program.name):
                self.assertTrue(os.access(program, os.X_OK))

    def test_image_has_the_app_the_instructions_and_the_shortcut(self):
        self.build()
        package = self.app.parent
        names = sorted(item.name for item in package.iterdir())
        self.assertEqual(names, sorted([f"{APP_NAME}.app", "Aplicativos", "LEIA-ME.txt"]))
        self.assertEqual(os.readlink(package / "Aplicativos"), "/Applications")
        (argv,) = self.argvs("hdiutil create")
        self.assertEqual(argv[argv.index("-format") + 1], "ULMO")
        self.assertEqual(argv[argv.index("-srcfolder") + 1], str(package))
        self.assertEqual(argv[argv.index("-volname") + 1], APP_NAME)

    def test_license_of_every_part_goes_along(self):
        self.build()
        folder = self.app / "Contents/Resources/licenses"
        self.assertEqual(
            sorted(file.name for file in folder.iterdir()),
            sorted(
                [
                    "Avisos de terceiros.md",
                    "LLVM.txt",
                    "dwds-recomp.txt",
                    "Play.txt",
                    "SDL2.txt",
                    "ps2-web-recomp.txt",
                    "wgpu-native.txt",
                ]
            ),
        )

    def test_names_inside_the_app_are_the_same_in_every_file_system(self):
        self.build()
        names = [file.relative_to(self.app).as_posix() for file in self.app.rglob("*")]
        self.assertGreater(len(names), 20)
        self.assertEqual([name for name in names if not name.isascii()], [])

    def test_signature_is_verified_again_inside_the_image(self):
        self.build()
        attach, detach = self.argvs("hdiutil attach")[0], self.argvs("hdiutil detach")[0]
        volume = attach[attach.index("-mountpoint") + 1]
        self.assertIn("-readonly", attach)
        self.assertIn("-nobrowse", attach)
        self.assertEqual(attach[-1], str(disk_image(self.paths).with_name("parcial.dmg")))
        self.assertEqual(detach[-1], volume)
        verify = self.argvs("codesign --verify")[-1]
        self.assertEqual(verify[1:], ["--verify", "--deep", "--strict", f"{volume}/{APP_NAME}.app"])

    def test_everything_is_signed_from_the_inside_out_and_verified(self):
        self.build()
        signed = [argv[-1] for argv in self.argvs("codesign --sign")]
        contents = self.app / "Contents"
        self.assertEqual(signed[-1], str(self.app))
        self.assertEqual(
            sorted(signed[:-1]),
            sorted(
                str(contents / name)
                for name in (
                    "MacOS/dwds-game",
                    "Helpers/clang",
                    "Helpers/eerecomp",
                    "Helpers/ld64.lld",
                    "Helpers/vurecomp",
                )
            ),
        )
        verify = self.argvs("codesign --verify")[0]
        self.assertEqual(verify[-3:], ["--deep", "--strict", str(self.app)])

    def test_game_program_is_built_apart_without_the_converted_code(self):
        self.build()
        (configure,) = self.argvs("cmake -S")
        self.assertIn("-DDWDS_APP=ON", configure)
        self.assertIn("-DCMAKE_OSX_DEPLOYMENT_TARGET=13.3", configure)
        self.assertIn(str(self.paths.app_build / "game"), configure)
        self.assertFalse(any("PS2_GENERATED" in word for word in configure))
        (build,) = self.argvs("cmake --build")
        self.assertEqual(build[-4:], ["--target", "dwds_game", "eerecomp", "vurecomp"])

    def test_leftovers_of_the_previous_package_do_not_go_along(self):
        self.write(self.app / "Contents/Resources/velho.txt")
        self.write(self.app.parent / "velho.txt")
        self.build()
        self.assertFalse((self.app / "Contents/Resources/velho.txt").exists())
        self.assertFalse((self.app.parent / "velho.txt").exists())


class RefusalTest(AppCase):
    def refused(self, message):
        self.write(disk_image(self.paths), b"imagem anterior")
        with self.assertRaisesRegex(DwdsError, message):
            self.build()
        self.assertNotIn("hdiutil create", self.steps())
        self.assertFalse(disk_image(self.paths).exists())

    def test_toolkit_has_to_be_ready(self):
        self.paths.gpu_library.unlink()
        with self.assertRaisesRegex(DwdsError, "./dwds setup"):
            self.build()
        self.assertEqual(self.calls, [])

    def test_game_code_inside_a_program_stops_the_image(self):
        self.program = b"\0__ZN3gen11fn_001c9420ERN3ps23CpuE\0"
        self.refused("dwds-game tem código convertido do jogo")

    def test_piece_of_the_disc_executable_stops_the_image(self):
        piece = bytes(range(256)) * 4
        self.write(self.paths.elf, piece)
        self.program = b"1234" + piece
        self.refused("dwds-game tem um trecho do executável do jogo")

    def test_local_folder_inside_a_program_stops_the_image(self):
        self.program = str(self.paths.root / "src/x.c").encode()
        self.refused("caminho desta máquina")

    def test_program_for_a_newer_macos_stops_the_image(self):
        self.minimum = "26.0"
        self.refused("pede macOS 26.0")

    def test_library_outside_the_system_stops_the_image(self):
        self.library = "/opt/homebrew/opt/sdl2/lib/libSDL2-2.0.0.dylib"
        self.refused("depende de /opt/homebrew/opt/sdl2/lib/libSDL2-2.0.0.dylib")

    def test_step_that_fails_stops_the_image(self):
        for step, message in (
            ("cmake -S", "configuração"),
            ("cmake --build", "compilação"),
            ("swiftc", "launcher"),
            ("iconutil", "ícone"),
            ("codesign --sign", "assinatura"),
            ("codesign --verify", "assinatura"),
        ):
            with self.subTest(step=step):
                self.calls.clear()
                self.codes = {step: 1}
                self.refused(message)

    def test_signature_that_breaks_inside_the_image_stops_it(self):
        self.damaged_in_image = True
        with self.assertRaisesRegex(AppError, "dentro do .dmg"):
            self.build()
        self.assertEqual(self.steps()[-1], "hdiutil detach")
        self.assertEqual(list(self.paths.app_build.glob("*.dmg")), [])

    def test_image_that_does_not_open_stops_it(self):
        self.codes = {"hdiutil attach": 1}
        with self.assertRaisesRegex(AppError, "não abriu"):
            self.build()
        self.assertNotIn("codesign --verify", self.steps()[-2:])
        self.assertEqual(list(self.paths.app_build.glob("*.dmg")), [])

    def test_image_that_fails_leaves_nothing_behind(self):
        self.codes = {"hdiutil create": 1}
        with self.assertRaisesRegex(AppError, "dmg"):
            self.build()
        self.assertFalse(disk_image(self.paths).exists())


class TextTest(unittest.TestCase):
    def test_bundle_tells_what_the_system_needs(self):
        fields = plistlib.loads(plistlib.dumps(info_plist()))
        self.assertEqual(fields["CFBundleName"], APP_NAME)
        self.assertEqual(fields["CFBundleExecutable"], "dwds-launcher")
        self.assertEqual(fields["CFBundleIdentifier"], "io.github.ytaloazeredo.dwds-recomp")
        self.assertEqual(fields["CFBundleShortVersionString"], APP_VERSION)
        self.assertEqual(fields["LSMinimumSystemVersion"], "13.3")
        self.assertEqual(fields["CFBundleIconFile"], "AppIcon")
        for folder in ("Documents", "Downloads", "Desktop", "RemovableVolumes", "NetworkVolumes"):
            with self.subTest(folder=folder):
                self.assertIn(
                    "imagem do jogo",
                    fields[
                        f"NS{folder}FolderUsageDescription"
                        if folder in ("Documents", "Downloads", "Desktop")
                        else f"NS{folder}UsageDescription"
                    ],
                )

    def test_name_avoids_the_brand_and_the_file_has_no_spaces(self):
        self.assertNotIn("digimon", APP_NAME.lower())
        self.assertNotIn(" ", disk_image(Paths(Path("/r"))).name)
        self.assertIn(APP_VERSION, disk_image(Paths(Path("/r"))).name)

    def test_instructions_cover_the_first_opening_and_the_fan_project_notice(self):
        text = read_me()
        for piece in (
            APP_NAME,
            "Abrir Mesmo Assim",
            "Privacidade e Segurança",
            "13.3",
            "não oficial",
            "próprio disco",
            "Application Support/dwds-recomp",
        ):
            with self.subTest(piece=piece):
                self.assertIn(piece, text)

    def test_name_is_written_in_one_place_only(self):
        folders = ("tools", "launcher", "src", "toolkit/host")
        found = [
            file.relative_to(ROOT).as_posix()
            for folder in folders
            for file in (ROOT / folder).rglob("*")
            if file.suffix in (".py", ".swift", ".cpp", ".txt")
            and APP_NAME in file.read_text(encoding="utf-8", errors="replace")
        ]
        self.assertEqual(found, ["tools/identity.py"])

    def test_brand_of_the_game_is_only_in_the_instructions(self):
        found = [
            file.relative_to(ROOT).as_posix()
            for folder in ("tools", "launcher")
            for file in (ROOT / folder).rglob("*")
            if file.suffix in (".py", ".swift")
            and re.search("digimon|data squad", file.read_text(encoding="utf-8"), re.IGNORECASE)
        ]
        self.assertEqual(found, ["tools/app_cmd.py"])
        self.assertEqual(read_me().lower().count("digimon"), 1)

    def test_errors_are_expected_errors(self):
        self.assertTrue(issubclass(app_cmd.AppError, DwdsError))


if __name__ == "__main__":
    unittest.main()
