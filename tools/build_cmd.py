from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping

from tools.errors import DwdsError, require
from tools.paths import Paths


class BuildError(DwdsError):
    pass


def configure_argv(paths: Paths) -> list[str]:
    return [
        "cmake",
        "-S",
        str(paths.root),
        "-B",
        str(paths.game_build),
        "-G",
        "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_CXX_COMPILER=clang++",
        "-DCMAKE_C_COMPILER=clang",
    ]


def build_argv(paths: Paths, jobs: int) -> list[str]:
    return ["cmake", "--build", str(paths.game_build), "-j", str(jobs)]


def run_build(
    paths: Paths, jobs: int, env: Mapping[str, str], run: Callable = subprocess.run
) -> None:
    require(paths.generated / "table.cpp", "falta o C++ gerado: rode ./dwds regen --explore")
    gpu_library = paths.toolkit / "third_party" / "wgpu-native" / "lib" / "libwgpu_native.a"
    require(gpu_library, "falta preparar o toolkit: rode ./dwds setup")
    if not (paths.game_build / "build.ninja").is_file():
        done = run(configure_argv(paths), env=env)
        if done.returncode != 0:
            raise BuildError(f"o CMake não configurou o build (código {done.returncode})")
    done = run(build_argv(paths, jobs), env=env)
    if done.returncode != 0:
        raise BuildError(f"o jogo não compilou (código {done.returncode})")
