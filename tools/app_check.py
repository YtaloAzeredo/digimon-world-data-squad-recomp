from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from tools.app_cmd import GAME, LAUNCHER, AppError, disk_image
from tools.conversion import files_under
from tools.disc import ELF_NAME
from tools.identity import APP_NAME
from tools.paths import Paths
from tools.smoke import evaluate, frame_hashes, script_argv


@contextmanager
def mounted(image: Path, volume: Path, env: Mapping[str, str], run: Callable) -> Iterator[Path]:
    argv = ["hdiutil", "attach", "-quiet", "-readonly", "-nobrowse", "-noautoopen"]
    done = run([*argv, "-mountpoint", str(volume), str(image)], env=dict(env))
    if done.returncode != 0:
        raise AppError(f"o .dmg não abriu (código {done.returncode}): {image}")
    try:
        yield volume / f"{APP_NAME}.app" / "Contents"
    finally:
        run(["hdiutil", "detach", "-quiet", str(volume)], env=dict(env))


def convert(
    contents: Path, data: Path, image: Path, env: Mapping[str, str], run: Callable
) -> dict[str, str]:
    argv = [str(contents / "MacOS" / LAUNCHER), "--app-command", "convert"]
    argv += ["--contents", str(contents), "--data", str(data), "--title", APP_NAME]
    done = run([*argv, "--iso", str(image)], env=dict(env), capture_output=True, encoding="utf-8")
    lines = (done.stdout or "").splitlines()
    if done.returncode != 0 or not lines:
        raise AppError(f"o app não respondeu ao processar o disco (código {done.returncode})")
    return json.loads(lines[-1])


def differences(expected: Mapping[str, str], found: Mapping[str, str]) -> list[str]:
    if not expected:
        return ["não há quadros do smoke para comparar: rode ./dwds smoke"]
    names = sorted(set(expected) | set(found))
    return [
        f"o quadro {name} não é igual ao do smoke"
        for name in names
        if expected.get(name) != found.get(name)
    ]


def up_to_date(paths: Paths) -> bool:
    packed = disk_image(paths).stat().st_mtime_ns
    folders = [paths.toolkit / name for name in ("recomp", "runtime", "host")]
    folders += [paths.root / "src", paths.root / "launcher", paths.root / "config"]
    files = [file for folder in folders for file in files_under(folder)]
    files += [paths.root / "CMakeLists.txt", paths.toolkit / "CMakeLists.txt"]
    return all(file.stat().st_mtime_ns <= packed for file in files if file.is_file())


def check_app(
    paths: Paths, image: Path, env: Mapping[str, str], run: Callable = subprocess.run
) -> int:
    if not up_to_date(paths):
        print("conferência do app pulada: ele é mais velho que o código (rode ./dwds app)")
        return 0
    folder = paths.app_build / "check"
    shutil.rmtree(folder, ignore_errors=True)
    data, volume, frames = folder / "data", folder / "volume", folder / "frames"
    for needed in (data, volume, frames):
        needed.mkdir(parents=True)
    log = folder / "check.log"
    with mounted(disk_image(paths), volume, env, run) as contents:
        answer = convert(contents, data, image, env, run)
        if "library" not in answer:
            print(f"app: o processamento dos dados falhou: {answer.get('error', answer)}")
            return 1
        game = data / "game"
        shutil.copyfile(contents / "Resources" / "conversion" / "entries.txt", game / "entries.txt")
        (game / "vu1").mkdir(exist_ok=True)
        argv = script_argv(contents / "MacOS" / GAME, game / ELF_NAME, image, folder)
        with log.open("w") as output:
            run(
                argv,
                stdout=output,
                stderr=subprocess.STDOUT,
                env={**env, "PS2_GAME_LIB": answer["library"]},
                cwd=str(folder),
            )
    found = frame_hashes(frames)
    problems = evaluate(log.read_text(errors="replace"), list(found.values()))
    problems += differences(frame_hashes(paths.smoke_dir / "frames"), found)
    if problems:
        for problem in problems:
            print(f"app: {problem}")
        print(f"a conferência do app falhou; log em {log}")
        return 1
    print(f"app ok: o disco foi processado a partir do .dmg e {len(found)} quadros idênticos")
    return 0
