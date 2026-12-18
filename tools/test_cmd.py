from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from tools.app_check import check_app
from tools.app_cmd import disk_image
from tools.env import ISO_VARIABLE
from tools.launcher import self_test, up_to_date
from tools.paths import Paths
from tools.smoke import run_smoke


def unit_argv() -> list[str]:
    return [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."]


def toolkit_argvs(paths: Paths, jobs: int) -> list[list[str]]:
    tests = str(paths.toolkit_tests)
    configure = ["cmake", "-S", str(paths.toolkit), "-B", tests, "-G", "Ninja"]
    return [
        [*configure, "-DCMAKE_BUILD_TYPE=Release", "-DPS2_BUILD_TESTS=ON"],
        ["cmake", "--build", tests, "-j", str(jobs)],
        ["ctest", "--test-dir", tests, "--output-on-failure"],
    ]


def failed(stage: str, code: int) -> int:
    print(f"falhou: {stage} (código {code})")
    return 1


def run_tests(
    paths: Paths,
    image: Path | None,
    jobs: int,
    env: Mapping[str, str],
    run: Callable = subprocess.run,
    smoke: Callable = run_smoke,
    launcher_test: Callable = self_test,
    app_check: Callable = check_app,
) -> int:
    print("== testes do Python", flush=True)
    unit_env = dict(env)
    if image is not None:
        unit_env[ISO_VARIABLE] = str(image)
    done = run(unit_argv(), cwd=paths.root, env=unit_env)
    if done.returncode != 0:
        return failed("testes do Python", done.returncode)
    if paths.gpu_library.is_file():
        print("== testes do toolkit", flush=True)
        for argv in toolkit_argvs(paths, jobs):
            done = run(argv, env=dict(env))
            if done.returncode != 0:
                return failed("testes do toolkit", done.returncode)
    else:
        print("testes do toolkit pulados: o toolkit ainda não foi preparado (rode ./dwds setup)")
    if up_to_date(paths):
        print("== launcher", flush=True)
        launcher_test(paths)
        print("launcher ok: as escolhas enviadas voltaram iguais, sem abrir janela")
    else:
        print(
            "teste do launcher pulado: ele não foi compilado ou é mais velho que o fonte "
            "(rode ./dwds build)"
        )
    if image is None:
        print("smoke pulado: nenhuma imagem do disco indicada (use --iso ou defina DWDS_ISO)")
        return 0
    if not paths.exe.is_file():
        print("smoke pulado: o jogo ainda não foi compilado (rode ./dwds build)")
        return 0
    print("== smoke", flush=True)
    code = smoke(paths, image, env)
    if code != 0:
        return code
    if not disk_image(paths).is_file():
        print("conferência do app pulada: ele ainda não foi gerado (rode ./dwds app)")
        return 0
    print("== app", flush=True)
    return app_check(paths, image, env)
