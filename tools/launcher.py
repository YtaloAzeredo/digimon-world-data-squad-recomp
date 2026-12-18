from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from tools.errors import DwdsError
from tools.identity import APP_NAME
from tools.paths import Paths
from tools.settings import Settings, valid


class LauncherError(DwdsError):
    pass


@dataclass(frozen=True)
class Choice:
    settings: Settings
    iso: Path | None


SELF_TEST = Choice(
    Settings(res=1440, aspect="21:9", fullscreen=True, volume=35),
    Path("/tmp/dwds autoteste/Jogo de PS2 - Disco 1.iso"),
)
SELF_TEST_NOTICE = "aviso de autoteste: não é um erro"
SELF_TEST_SECONDS = 60


def launcher_argv(
    paths: Paths, settings: Settings, iso: Path | None, notice: str | None
) -> list[str]:
    argv = [str(paths.launcher), "--title", APP_NAME, "--saves", str(paths.memcard.parent)]
    argv += ["--res", str(settings.res), "--aspect", settings.aspect]
    argv += ["--volume", str(settings.volume), "--fullscreen", "1" if settings.fullscreen else "0"]
    if iso is not None:
        argv += ["--iso", str(iso)]
    if notice:
        argv += ["--notice", notice]
    return argv


def parse_choice(output: str) -> Choice | None:
    text = output.strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    fields = ("res", "aspect", "fullscreen", "volume")
    understood = (
        isinstance(data, dict)
        and all(valid(field, data.get(field)) for field in fields)
        and isinstance(data.get("iso"), str)
    )
    if not understood:
        raise LauncherError(f"o launcher devolveu uma resposta que o dwds não entende: {text!r}")
    settings = Settings(**{field: data[field] for field in fields})
    return Choice(settings, Path(data["iso"]) if data["iso"] else None)


def answer(argv: list[str], run: Callable, timeout: int | None = None) -> Choice | None:
    try:
        done = run(argv, capture_output=True, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise LauncherError(f"o launcher não terminou em {timeout} segundos") from error
    if done.returncode != 0:
        detail = (done.stderr or "").strip()
        raise LauncherError(
            f"o launcher terminou com erro (código {done.returncode})"
            + (f": {detail}" if detail else "")
        )
    return parse_choice(done.stdout or "")


def ask(
    paths: Paths,
    settings: Settings,
    iso: Path | None,
    notice: str | None,
    run: Callable = subprocess.run,
) -> Choice | None:
    return answer(launcher_argv(paths, settings, iso, notice), run)


def sources(paths: Paths) -> list[Path]:
    return sorted(paths.launcher_source.parent.glob("*.swift"))


def compile_argv(paths: Paths, target: Path, minimum: str | None = None) -> list[str]:
    argv = ["swiftc", "-swift-version", "5", "-O"]
    if minimum:
        argv += ["-target", f"arm64-apple-macos{minimum}"]
    return [*argv, "-o", str(target), *(str(source) for source in sources(paths))]


def up_to_date(paths: Paths) -> bool:
    if not paths.launcher.is_file():
        return False
    built = paths.launcher.stat().st_mtime_ns
    return all(source.stat().st_mtime_ns <= built for source in sources(paths))


def build_launcher(paths: Paths, env: Mapping[str, str], run: Callable = subprocess.run) -> bool:
    if not paths.launcher_source.is_file():
        where = paths.launcher_source.relative_to(paths.root).as_posix()
        raise LauncherError(f"falta {where}: a cópia do projeto está incompleta, baixe-a de novo")
    if up_to_date(paths):
        return False
    paths.launcher.parent.mkdir(parents=True, exist_ok=True)
    done = run(compile_argv(paths, paths.launcher), env=env)
    if done.returncode != 0:
        raise LauncherError(f"o launcher não compilou (código {done.returncode})")
    return True


def self_test(paths: Paths, run: Callable = subprocess.run) -> None:
    program, *options = launcher_argv(paths, SELF_TEST.settings, SELF_TEST.iso, SELF_TEST_NOTICE)
    found = answer([program, "--self-test", *options], run, SELF_TEST_SECONDS)
    if found != SELF_TEST:
        raise LauncherError(
            f"o launcher devolveu escolhas diferentes das enviadas: enviado {SELF_TEST}, "
            f"recebido {found}"
        )
