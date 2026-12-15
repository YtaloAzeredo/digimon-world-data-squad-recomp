from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from tools.disc import ELF_NAME
from tools.errors import DwdsError, require
from tools.machine import detect_jobs, tool_env
from tools.paths import Paths
from tools.setup_cmd import GAME, link_work_dirs

JOBS_VARIABLE = "PS2_NINJA_JOBS"


class RegenError(DwdsError):
    pass


def normalize_token(token: str) -> str:
    name, _, address = token.rpartition(":")
    try:
        value = int(address, 16)
    except ValueError:
        raise RegenError(f"endereço inválido na lista de entradas: {token}") from None
    return (f"{name}:" if name else "") + f"{value:x}"


def read_entries(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {normalize_token(token) for token in path.read_text().split()}


def write_entries(path: Path, entries: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{token}\n" for token in sorted(entries)))


def seed_entries(paths: Paths) -> None:
    seeds = read_entries(paths.port_entries) | read_entries(paths.own_entries)
    write_entries(paths.entries, seeds | read_entries(paths.entries))


def fold_new_entries(paths: Paths) -> int:
    found = read_entries(paths.entries) - read_entries(paths.port_entries)
    write_entries(paths.own_entries, found)
    return len(found)


def ensure_iso_link(paths: Paths, iso: Path) -> None:
    link = paths.iso_link
    target = iso.resolve()
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink():
        if link.exists() and link.resolve() == target:
            return
        link.unlink()
    elif link.exists():
        raise RegenError(f"{link} existe e não é um link: apague esse arquivo e repita")
    link.symlink_to(target)


def explore_argv(paths: Paths, iso: Path, bash: str, extra: Sequence[str]) -> list[str]:
    script = paths.toolkit / "scripts" / "port.sh"
    return [bash, str(script), GAME, str(iso), "--native-only", "--quick", *extra]


def translate_argvs(paths: Paths, iso: Path) -> list[list[str]]:
    argvs = []
    if not paths.elf.is_file():
        reader = paths.toolkit / "scripts" / "disc.py"
        extract = [sys.executable, "-I", str(reader), "extract", str(iso), str(paths.disc_dir)]
        argvs.append([*extract, "SYSTEM.CNF", ELF_NAME])
    translate = [str(paths.eerecomp), str(paths.elf), "--entries", str(paths.entries)]
    argvs.append([*translate, "--probes", str(paths.port_probes), "--out", str(paths.generated)])
    if any(paths.vu1.glob("*.bin")):
        argvs.append([str(paths.vurecomp), str(paths.vu1), str(paths.generated)])
    return argvs


def tool_name(argv: Sequence[str]) -> str:
    return Path(argv[2] if argv[0] == sys.executable else argv[0]).name


def run_tool(argv: Sequence[str], run: Callable) -> None:
    done = run(list(argv), capture_output=True, text=True)
    name = tool_name(argv)
    if done.returncode != 0:
        output = ((done.stdout or "") + (done.stderr or "")).strip().splitlines()
        tail = "\n".join(output[-15:])
        raise RegenError(f"{name} falhou (código {done.returncode}):\n{tail}")
    lines = (done.stdout or "").strip().splitlines()
    if lines:
        print(f"{name}: {lines[-1]}")


def run_regen(
    paths: Paths,
    iso: Path,
    explore: bool,
    extra: Sequence[str],
    env: Mapping[str, str],
    bash: str,
    run: Callable = subprocess.run,
) -> None:
    require(paths.eerecomp, "falta preparar o toolkit: rode ./dwds setup")
    link_work_dirs(paths)
    seed_entries(paths)
    ensure_iso_link(paths, iso)
    if explore:
        explore_env = tool_env(env, bash)
        explore_env.setdefault(JOBS_VARIABLE, str(detect_jobs()))
        argv = explore_argv(paths, iso, bash, extra)
        done = run(argv, cwd=str(paths.toolkit), env=explore_env)
        if done.returncode != 0:
            raise RegenError(
                f"a exploração (scripts/port.sh do toolkit) falhou (código {done.returncode})"
            )
        seed_entries(paths)
    for argv in translate_argvs(paths, iso):
        run_tool(argv, run)
    found = fold_new_entries(paths)
    print(f"C++ do jogo gerado em {paths.generated}; endereços que o port não tinha: {found}")
