from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from tools.errors import DwdsError
from tools.machine import tool_env
from tools.patches import apply_series, restore
from tools.paths import Paths

GAME = "dwds"


class SetupError(DwdsError):
    pass


def git(folder: Path, run: Callable, *arguments: str) -> subprocess.CompletedProcess:
    return run(["git", "-C", str(folder), *arguments], capture_output=True, text=True)


def git_output(folder: Path, run: Callable, *arguments: str) -> str:
    done = git(folder, run, *arguments)
    if done.returncode != 0:
        command = " ".join(arguments)
        raise SetupError(f"git {command} falhou em {folder}: {done.stderr.strip()}")
    return done.stdout.strip()


def patch_series(paths: Paths) -> list[Path]:
    return [paths.port_patch, *sorted(paths.own_patches.glob("*.patch"))]


def module_path(paths: Paths, folder: Path) -> str:
    return folder.relative_to(paths.root).as_posix()


def pinned_toolkit(paths: Paths, run: Callable) -> str | None:
    listing = git_output(paths.root, run, "ls-files", "-s", "--", module_path(paths, paths.toolkit))
    fields = listing.split()
    return fields[1] if len(fields) >= 2 and fields[0] == "160000" else None


def sync_submodules(paths: Paths, force: bool = False, run: Callable = subprocess.run) -> None:
    if (paths.toolkit / ".git").exists():
        pinned = pinned_toolkit(paths, run)
        if pinned and pinned != git_output(paths.toolkit, run, "rev-parse", "HEAD"):
            restore(paths.toolkit, paths.patch_stamp, force, run)
    modules = [module_path(paths, paths.toolkit), module_path(paths, paths.port)]
    done = git(paths.root, run, "submodule", "update", "--init", "--", *modules)
    if done.returncode != 0:
        raise SetupError(f"não foi possível preparar os submódulos: {done.stderr.strip()}")


def check_pins(paths: Paths, run: Callable = subprocess.run) -> None:
    entry = git_output(paths.port, run, "ls-tree", "HEAD", "ps2recomp").split()
    if len(entry) < 3 or entry[1] != "commit":
        raise SetupError(f"o port de referência em {paths.port} não fixa um commit do toolkit")
    ours = git_output(paths.toolkit, run, "rev-parse", "HEAD")
    if entry[2] != ours:
        raise SetupError(
            f"o port de referência fixa o toolkit em {entry[2]}, mas o nosso submódulo está em "
            f"{ours}: os dois submódulos precisam ser atualizados juntos"
        )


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
    force: bool = False,
    run: Callable = subprocess.run,
) -> None:
    sync_submodules(paths, force, run)
    check_pins(paths, run)
    apply_series(paths.toolkit, patch_series(paths), paths.patch_stamp, force, run)
    script = paths.toolkit / "scripts" / "setup.sh"
    done = run(
        [bash, str(script), "--native-only"], cwd=str(paths.toolkit), env=tool_env(env, bash)
    )
    if done.returncode != 0:
        raise SetupError(f"o scripts/setup.sh do toolkit falhou (código {done.returncode})")
    link_work_dirs(paths)
