from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from tools.errors import DwdsError
from tools.machine import tool_env
from tools.paths import Paths

GAME = "dwds"


class SetupError(DwdsError):
    pass


def link(source: Path, target: Path) -> None:
    source.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        if source.resolve() == target.resolve():
            return
        source.unlink()
    elif source.exists():
        raise SetupError(f"{source} existe e não é um link: mova ou apague essa pasta e repita")
    source.symlink_to(target, target_is_directory=True)


def link_work_dirs(paths: Paths) -> None:
    for folder in (paths.disc_dir, paths.vu1, paths.game_data / "shots", paths.generated):
        folder.mkdir(parents=True, exist_ok=True)
    link(paths.toolkit / "games" / GAME, paths.game_data)
    link(paths.toolkit / "generated" / GAME, paths.generated)


def run_setup(
    paths: Paths,
    env: Mapping[str, str],
    bash: str,
    run: Callable = subprocess.run,
) -> None:
    script = paths.toolkit / "scripts" / "setup.sh"
    if not script.is_file():
        where = script.relative_to(paths.root).as_posix()
        raise SetupError(f"falta {where}: a cópia do projeto está incompleta, baixe-a de novo")
    done = run(
        [bash, str(script), "--native-only"], cwd=str(paths.toolkit), env=tool_env(env, bash)
    )
    if done.returncode != 0:
        raise SetupError(f"o scripts/setup.sh do toolkit falhou (código {done.returncode})")
    link_work_dirs(paths)
