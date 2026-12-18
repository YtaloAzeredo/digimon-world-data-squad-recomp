from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from tools import (
    app_cmd,
    build_cmd,
    disc,
    launcher,
    machine,
    play,
    regen,
    run_cmd,
    setup_cmd,
    smoke,
    test_cmd,
)
from tools.env import configured_iso, resolve_iso
from tools.errors import DwdsError
from tools.paths import Paths

DESCRIPTION = (
    "port nativo para macOS: prepara, gera, compila e executa o jogo a partir do seu disco "
    "(SLUS-215.98, NTSC-U)."
)


def iso_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--iso",
        metavar="CAMINHO",
        help="imagem do disco; sem ela, vale DWDS_ISO (do ambiente ou do arquivo .env)",
    )


def image_from(args: argparse.Namespace, paths: Paths) -> Path:
    image = resolve_iso(args.iso, os.environ, paths.env_file)
    disc.verify(image)
    return image


def verify_command(args: argparse.Namespace, paths: Paths) -> int:
    image_from(args, paths)
    print(f"disco conferido: {disc.ELF_NAME}, SHA-1 do executável {disc.ELF_SHA1}")
    return 0


def doctor_command(args: argparse.Namespace, paths: Paths) -> int:
    requirements = machine.check_requirements()
    for requirement in requirements:
        if requirement.ok:
            print(f"ok     {requirement.name}: {requirement.detail}")
        else:
            print(
                f"falta  {requirement.name}: {requirement.detail}; instale com: {requirement.hint}"
            )
    missing = [requirement for requirement in requirements if not requirement.ok]
    if missing:
        print(f"faltam {len(missing)} requisito(s)")
        return 1
    print("tudo certo")
    return 0


def bash_or_fail() -> str:
    bash = machine.find_bash(shutil.which, subprocess.run)
    if bash is None:
        raise DwdsError("falta um bash 4 ou mais novo: rode ./dwds doctor para ver como instalar")
    return bash


def setup_command(args: argparse.Namespace, paths: Paths) -> int:
    setup_cmd.run_setup(paths, os.environ, bash_or_fail())
    print("toolkit pronto")
    return 0


def extra_option(parser: argparse.ArgumentParser, target: str) -> None:
    parser.add_argument(
        "extra",
        nargs=argparse.REMAINDER,
        metavar="-- ARGUMENTOS",
        help=f"depois de --, argumentos repassados {target}",
    )


def extra_arguments(args: argparse.Namespace) -> list[str]:
    extra = list(args.extra)
    return extra[1:] if extra[:1] == ["--"] else extra


def regen_options(parser: argparse.ArgumentParser) -> None:
    iso_option(parser)
    parser.add_argument(
        "--explore",
        action="store_true",
        help="roda antes a exploração sem janela, que grava os programas de VU1 e os endereços",
    )
    extra_option(parser, "ao port.sh do toolkit")


def regen_command(args: argparse.Namespace, paths: Paths) -> int:
    image = image_from(args, paths)
    regen.run_regen(paths, image, args.explore, extra_arguments(args), os.environ, bash_or_fail())
    return 0


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("precisa ser 1 ou mais")
    return value


def jobs_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--jobs",
        type=positive,
        metavar="N",
        help="compilações em paralelo; o padrão sai dos núcleos e da memória da máquina",
    )


def build_everything(paths: Paths, jobs: int) -> None:
    build_cmd.run_build(paths, jobs, os.environ)
    launcher.build_launcher(paths, os.environ)


def build_command(args: argparse.Namespace, paths: Paths) -> int:
    build_everything(paths, args.jobs or machine.detect_jobs())
    print(f"jogo compilado em {paths.exe}; launcher em {paths.launcher}")
    return 0


def smoke_command(args: argparse.Namespace, paths: Paths) -> int:
    return smoke.run_smoke(paths, image_from(args, paths), os.environ)


def volume(text: str) -> int:
    value = int(text)
    if not 0 <= value <= run_cmd.MAX_VOLUME:
        raise argparse.ArgumentTypeError(f"precisa ser de 0 a {run_cmd.MAX_VOLUME}")
    return value


def run_options(parser: argparse.ArgumentParser) -> None:
    iso_option(parser)
    parser.add_argument(
        "--aspect",
        choices=run_cmd.ASPECTS,
        help=f"proporção da tela; sem ela, vale a última usada (ou {run_cmd.DEFAULT_ASPECT})",
    )
    parser.add_argument(
        "--res",
        type=int,
        choices=tuple(run_cmd.SCALES),
        help=f"resolução interna, em linhas; sem ela, vale a última usada (ou {run_cmd.DEFAULT_RES})",
    )
    parser.add_argument(
        "--fullscreen",
        action=argparse.BooleanOptionalAction,
        help="tela cheia ou janela; sem elas, vale a última escolha (ou janela)",
    )
    parser.add_argument(
        "--volume",
        type=volume,
        metavar="N",
        help=f"volume do jogo, de 0 a {run_cmd.MAX_VOLUME}; sem ela, vale o último usado (ou 100)",
    )
    parser.add_argument(
        "--no-launcher",
        action="store_true",
        help="abre o jogo direto, com as últimas escolhas e as opções dadas, sem mostrar o "
        "launcher e sem gravar nada",
    )
    extra_option(parser, "ao executável do jogo")


def run_command(args: argparse.Namespace, paths: Paths) -> int:
    request = play.Request(
        iso=args.iso,
        res=args.res,
        aspect=args.aspect,
        fullscreen=args.fullscreen,
        volume=args.volume,
        launcher=not args.no_launcher,
        extra=extra_arguments(args),
    )
    return play.play(paths, request, os.environ)


def install_command(args: argparse.Namespace, paths: Paths) -> int:
    print("== 1/4 conferindo o disco", flush=True)
    image = image_from(args, paths)
    print("== 2/4 preparando o toolkit", flush=True)
    bash = bash_or_fail()
    setup_cmd.run_setup(paths, os.environ, bash)
    print("== 3/4 gerando o C++ do jogo", flush=True)
    regen.run_regen(paths, image, True, [], os.environ, bash)
    print("== 4/4 compilando o jogo e o launcher", flush=True)
    build_everything(paths, machine.detect_jobs())
    print(f"jogo pronto em {paths.exe}; para jogar: ./dwds run")
    return 0


def test_command(args: argparse.Namespace, paths: Paths) -> int:
    configured = configured_iso(args.iso, os.environ, paths.env_file)
    image = image_from(args, paths) if configured else None
    return test_cmd.run_tests(paths, image, machine.detect_jobs(), os.environ)


def app_command(args: argparse.Namespace, paths: Paths) -> int:
    image = app_cmd.run_app(paths, args.jobs or os.cpu_count() or 1, os.environ)
    print(f"app pronto em {image}")
    return 0


COMMANDS: dict[str, Callable] = {
    "doctor": doctor_command,
    "verify": verify_command,
    "install": install_command,
    "setup": setup_command,
    "regen": regen_command,
    "build": build_command,
    "run": run_command,
    "smoke": smoke_command,
    "test": test_command,
    "app": app_command,
}
HELP: dict[str, str] = {
    "doctor": "confere os requisitos da máquina e diz o que falta instalar",
    "verify": "confere, sem escrever nada, se a imagem é o disco suportado",
    "install": "faz tudo de uma vez: verify, setup, regen --explore e build",
    "setup": "baixa a wgpu-native e compila as ferramentas do toolkit que vem no projeto",
    "regen": "gera o C++ do jogo em build/ a partir do disco",
    "build": "compila o jogo em build/game, com o paralelismo limitado, e o launcher",
    "run": "abre o launcher e, dele, o jogo numa janela; o memory card fica em save_data/",
    "smoke": "roda o jogo sem janela por roteiro e confere o log e os quadros",
    "test": "roda os testes do Python, os do toolkit, o autoteste do launcher, o smoke e a "
    "conferência do app; avisa o que pulou",
    "app": "gera o app para distribuir, em .dmg, sem nada do jogo dentro; não usa o disco",
}
OPTIONS: dict[str, Callable[[argparse.ArgumentParser], None]] = {
    "verify": iso_option,
    "install": iso_option,
    "regen": regen_options,
    "build": jobs_option,
    "run": run_options,
    "smoke": iso_option,
    "test": iso_option,
    "app": jobs_option,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dwds", description=DESCRIPTION)
    commands = parser.add_subparsers(dest="command", metavar="comando")
    for name in COMMANDS:
        child = commands.add_parser(name, help=HELP.get(name), description=HELP.get(name))
        configure = OPTIONS.get(name)
        if configure:
            configure(child)
    return parser


def system_failure(error: OSError) -> str:
    name = str(error.filename or "")
    if isinstance(error, FileNotFoundError) and name and os.sep not in name:
        return f"não encontrei o programa {name}: rode ./dwds doctor para ver o que falta instalar"
    return f"{error.strerror or error}: {name}" if name else str(error)


def main(argv: Sequence[str]) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else 2
    if args.command is None:
        parser.print_help(sys.stderr)
        return 2
    try:
        result = COMMANDS[args.command](args, Paths.discover())
    except DwdsError as error:
        print(f"dwds: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"dwds: {system_failure(error)}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("dwds: interrompido", file=sys.stderr)
        return 130
    return int(result or 0)
