import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import toolchain
from tools.errors import DwdsError
from tools.paths import Paths
from tools.toolchain import ToolchainError, ensure_llvm, ensure_sdl2

ARCHIVE = b"arquivo de teste"
PRODUCTS = {
    "llvm": ("bin/clang", "bin/lld"),
    "sdl2": ("lib/libSDL2.a", "lib/cmake/SDL2/sdl2-config.cmake"),
}


class ToolchainCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.paths = Paths(Path(holder.name).resolve())
        self.calls = []
        self.failing = None
        self.content = ARCHIVE
        digest = hashlib.sha256(ARCHIVE).hexdigest()
        for name in ("LLVM", "SDL2"):
            source = getattr(toolchain, name)
            changed = toolchain.Source(source.name, source.version, source.url, digest)
            patch = mock.patch.object(toolchain, name, changed)
            patch.start()
            self.addCleanup(patch.stop)

    def never(self, argv, **options):
        self.fail(f"não devia executar {argv}")

    def write(self, path, data=b"x"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def step(self, argv):
        if argv[0] == "cmake":
            return next(
                (word[2:] for word in argv if word in ("--build", "--install")), "configure"
            )
        return argv[0]

    def fake(self, argv, **options):
        step = self.step(argv)
        self.calls.append((step, list(argv), options))
        if step == self.failing:
            return subprocess.CompletedProcess(argv, 1)
        if step == "curl":
            self.write(Path(argv[argv.index("-o") + 1]), self.content)
        if step == "tar":
            folder = Path(argv[argv.index("-C") + 1])
            for name in (
                "llvm/LICENSE.TXT",
                "llvm/CMakeLists.txt",
                "LICENSE.txt",
                "CMakeLists.txt",
            ):
                self.write(folder / name)
        if step == "build":
            for name in PRODUCTS["llvm"]:
                self.write(Path(argv[argv.index("--build") + 1]) / name)
        if step == "install":
            for name in PRODUCTS["sdl2"]:
                self.write(Path(argv[argv.index("--prefix") + 1]) / name)
        return subprocess.CompletedProcess(argv, 0)

    def steps(self):
        return [step for step, _, _ in self.calls]

    def argv(self, step):
        return next(argv for found, argv, _ in self.calls if found == step)


class SourceTest(unittest.TestCase):
    def test_versions_and_hashes_are_fixed(self):
        self.assertEqual(toolchain.LLVM.version, "23.1.8")
        self.assertEqual(
            toolchain.LLVM.sha256,
            "3c29e3e3f31b01df916fabbbf3590bb1901e6e88f96daa1891f9722a33916433",
        )
        self.assertEqual(toolchain.SDL2.version, "2.32.10")
        self.assertEqual(
            toolchain.SDL2.sha256,
            "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165",
        )
        for source in (toolchain.LLVM, toolchain.SDL2):
            self.assertTrue(source.url.startswith("https://github.com/"))
            self.assertIn(source.version, source.url)

    def test_the_oldest_macos_is_the_one_the_tools_compile_for(self):
        self.assertEqual(toolchain.MACOS_MINIMUM, "13.3")


class LlvmTest(ToolchainCase):
    def test_builds_the_two_programs_and_keeps_the_license(self):
        folder = ensure_llvm(self.paths, 3, {"PATH": "/x"}, run=self.fake)
        self.assertEqual(self.steps(), ["curl", "tar", "configure", "build", "strip", "strip"])
        self.assertEqual(folder, self.paths.app_deps / "llvm-23.1.8")
        names = sorted(
            str(file.relative_to(folder)) for file in folder.rglob("*") if file.is_file()
        )
        self.assertEqual(names, ["LICENSE.txt", "bin/clang", "bin/ld64.lld"])
        self.assertTrue(all(options["env"] == {"PATH": "/x"} for _, _, options in self.calls))

    def test_compiler_is_small_and_made_for_the_oldest_macos(self):
        ensure_llvm(self.paths, 3, {}, run=self.fake)
        configure = self.argv("configure")
        for option in (
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_OSX_DEPLOYMENT_TARGET=13.3",
            "-DCMAKE_OSX_ARCHITECTURES=arm64",
            "-DLLVM_ENABLE_PROJECTS=clang;lld",
            "-DLLVM_TARGETS_TO_BUILD=AArch64",
            "-DLLVM_ENABLE_ZLIB=OFF",
            "-DLLVM_ENABLE_ZSTD=OFF",
            "-DLLVM_ENABLE_LIBXML2=OFF",
            "-DLLVM_ENABLE_LIBEDIT=OFF",
        ):
            with self.subTest(option=option):
                self.assertIn(option, configure)
        self.assertEqual(self.argv("build")[-5:], ["-j", "3", "--target", "clang", "lld"])

    def test_second_call_does_nothing(self):
        first = ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual(ensure_llvm(self.paths, 3, {}, run=self.never), first)

    def test_work_folder_is_removed_at_the_end(self):
        ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual([item.name for item in self.paths.app_deps.iterdir()], ["llvm-23.1.8"])

    def test_wrong_hash_stops_before_extracting_and_is_downloaded_again(self):
        self.content = b"outro arquivo"
        with self.assertRaisesRegex(ToolchainError, "SHA-256"):
            ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual(self.steps(), ["curl"])
        self.content = ARCHIVE
        ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual(self.steps()[:3], ["curl", "curl", "tar"])

    def test_interrupted_build_continues_without_downloading_again(self):
        self.failing = "build"
        with self.assertRaisesRegex(ToolchainError, "llvm.*código 1"):
            ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertFalse((self.paths.app_deps / "llvm-23.1.8").exists())
        self.failing = None
        self.calls.clear()
        ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual(self.steps(), ["configure", "build", "strip", "strip"])

    def test_interrupted_extraction_starts_over(self):
        self.failing = "tar"
        with self.assertRaises(ToolchainError):
            ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.failing = None
        self.calls.clear()
        ensure_llvm(self.paths, 3, {}, run=self.fake)
        self.assertEqual(self.steps()[0], "tar")

    def test_errors_are_expected_errors(self):
        self.assertTrue(issubclass(ToolchainError, DwdsError))


class PrivacyTest(ToolchainCase):
    def test_programs_do_not_carry_the_folder_where_they_were_built(self):
        for build in (ensure_llvm, ensure_sdl2):
            with self.subTest(build=build.__name__):
                self.calls.clear()
                folder = build(self.paths, 3, {}, run=self.fake)
                work = folder.with_name(folder.name + ".work")
                for language in ("C", "CXX"):
                    self.assertIn(
                        f'-DCMAKE_{language}_FLAGS="-ffile-prefix-map={work}=."',
                        self.argv("configure"),
                    )


class SdlTest(ToolchainCase):
    def test_builds_only_the_static_library(self):
        folder = ensure_sdl2(self.paths, 3, {}, run=self.fake)
        self.assertEqual(self.steps(), ["curl", "tar", "configure", "build", "install"])
        self.assertEqual(folder, self.paths.app_deps / "sdl2-2.32.10")
        configure = self.argv("configure")
        for option in (
            "-DSDL_STATIC=ON",
            "-DSDL_SHARED=OFF",
            "-DCMAKE_OSX_DEPLOYMENT_TARGET=13.3",
            "-DCMAKE_OSX_ARCHITECTURES=arm64",
        ):
            with self.subTest(option=option):
                self.assertIn(option, configure)
        self.assertTrue((folder / "lib/libSDL2.a").is_file())
        self.assertTrue((folder / "LICENSE.txt").is_file())

    def test_second_call_does_nothing(self):
        ensure_sdl2(self.paths, 3, {}, run=self.fake)
        ensure_sdl2(self.paths, 3, {}, run=self.never)


if __name__ == "__main__":
    unittest.main()
