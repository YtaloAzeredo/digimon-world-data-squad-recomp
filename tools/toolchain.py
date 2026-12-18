from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tools.errors import DwdsError
from tools.paths import Paths

MACOS_MINIMUM = "13.3"


class ToolchainError(DwdsError):
    pass


@dataclass(frozen=True)
class Source:
    name: str
    version: str
    url: str
    sha256: str

    @property
    def label(self) -> str:
        return f"{self.name}-{self.version}"


LLVM = Source(
    "llvm",
    "23.1.8",
    "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.8/"
    "llvm-project-23.1.8.src.tar.xz",
    "3c29e3e3f31b01df916fabbbf3590bb1901e6e88f96daa1891f9722a33916433",
)
SDL2 = Source(
    "sdl2",
    "2.32.10",
    "https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10.tar.gz",
    "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165",
)
LLVM_FOLDERS = ("llvm", "clang", "lld", "cmake", "third-party", "libunwind", "libc")
LLVM_OFF = (
    "LLVM_INCLUDE_TESTS",
    "LLVM_INCLUDE_EXAMPLES",
    "LLVM_INCLUDE_BENCHMARKS",
    "LLVM_INCLUDE_DOCS",
    "CLANG_INCLUDE_TESTS",
    "CLANG_ENABLE_STATIC_ANALYZER",
    "CLANG_ENABLE_OBJC_REWRITER",
    "LLVM_ENABLE_ZLIB",
    "LLVM_ENABLE_ZSTD",
    "LLVM_ENABLE_LIBXML2",
    "LLVM_ENABLE_LIBEDIT",
    "LLVM_ENABLE_PLUGINS",
    "CLANG_PLUGIN_SUPPORT",
    "LLVM_ENABLE_ASSERTIONS",
)


@dataclass(frozen=True)
class Builder:
    source: Source
    deps: Path
    env: Mapping[str, str]
    run: Callable

    @property
    def target(self) -> Path:
        return self.deps / self.source.label

    @property
    def work(self) -> Path:
        return self.deps / f"{self.source.label}.work"

    @property
    def code(self) -> Path:
        return self.work / "src"

    @property
    def build(self) -> Path:
        return self.work / "build"

    def step(self, what: str, argv: Sequence[str]) -> None:
        code = self.run(list(argv), env=dict(self.env)).returncode
        if code != 0:
            raise ToolchainError(f"{self.source.name}: {what} falhou (código {code})")

    def fetch(self) -> Path:
        archive = self.work / self.source.url.rpartition("/")[2]
        if archive.is_file():
            return archive
        self.work.mkdir(parents=True, exist_ok=True)
        partial = archive.with_name(archive.name + ".part")
        self.step("o download", ["curl", "-fsSL", "-o", str(partial), self.source.url])
        digest = hashlib.sha256(partial.read_bytes()).hexdigest()
        if digest != self.source.sha256:
            partial.unlink()
            raise ToolchainError(
                f"{self.source.name}: o arquivo baixado tem SHA-256 {digest}, "
                f"esperado {self.source.sha256}"
            )
        return partial.rename(archive)

    def extract(self, members: Sequence[str] = ()) -> None:
        if self.code.is_dir():
            return
        archive = self.fetch()
        partial = self.work / "src.part"
        if partial.is_dir():
            shutil.rmtree(partial)
        partial.mkdir(parents=True)
        extract = ["tar", "-xf", str(archive), "-C", str(partial), "--strip-components", "1"]
        self.step("a extração", [*extract, *members])
        partial.rename(self.code)

    def configure(self, code: Path, options: Sequence[str]) -> None:
        argv = ["cmake", "-S", str(code), "-B", str(self.build), "-G", "Ninja", "-Wno-dev"]
        argv += ["-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_OSX_ARCHITECTURES=arm64"]
        argv.append(f"-DCMAKE_OSX_DEPLOYMENT_TARGET={MACOS_MINIMUM}")
        argv += [
            f'-DCMAKE_{language}_FLAGS="-ffile-prefix-map={self.work}=."'
            for language in ("C", "CXX")
        ]
        self.step("a configuração", [*argv, *options])

    def compile(self, jobs: int, targets: Sequence[str] = ()) -> None:
        argv = ["cmake", "--build", str(self.build), "-j", str(jobs)]
        self.step("a compilação", [*argv, *(["--target", *targets] if targets else [])])

    def finish(self, product: Path) -> Path:
        product.rename(self.target)
        shutil.rmtree(self.work)
        return self.target


def ensure_llvm(
    paths: Paths, jobs: int, env: Mapping[str, str], run: Callable = subprocess.run
) -> Path:
    builder = Builder(LLVM, paths.app_deps, env, run)
    if builder.target.is_dir():
        return builder.target
    top = f"llvm-project-{LLVM.version}.src"
    builder.extract([f"{top}/{folder}" for folder in LLVM_FOLDERS])
    options = ["-DLLVM_ENABLE_PROJECTS=clang;lld", "-DLLVM_TARGETS_TO_BUILD=AArch64"]
    options.append(f"-DLLVM_DEFAULT_TARGET_TRIPLE=arm64-apple-macosx{MACOS_MINIMUM}")
    options += [f"-D{name}=OFF" for name in LLVM_OFF]
    builder.configure(builder.code / "llvm", options)
    builder.compile(jobs, ["clang", "lld"])
    product = builder.work / "product"
    if product.is_dir():
        shutil.rmtree(product)
    (product / "bin").mkdir(parents=True)
    for built, shipped in (("clang", "clang"), ("lld", "ld64.lld")):
        program = product / "bin" / shipped
        shutil.copy(builder.build / "bin" / built, program)
        builder.step("a limpeza dos símbolos", ["strip", str(program)])
    shutil.copy(builder.code / "llvm" / "LICENSE.TXT", product / "LICENSE.txt")
    return builder.finish(product)


def ensure_sdl2(
    paths: Paths, jobs: int, env: Mapping[str, str], run: Callable = subprocess.run
) -> Path:
    builder = Builder(SDL2, paths.app_deps, env, run)
    if builder.target.is_dir():
        return builder.target
    builder.extract()
    builder.configure(
        builder.code, ["-DSDL_STATIC=ON", "-DSDL_SHARED=OFF", "-DSDL_TEST=OFF", "-DSDL_TESTS=OFF"]
    )
    builder.compile(jobs)
    product = builder.work / "product"
    builder.step(
        "a instalação", ["cmake", "--install", str(builder.build), "--prefix", str(product)]
    )
    shutil.copy(builder.code / "LICENSE.txt", product / "LICENSE.txt")
    return builder.finish(product)
