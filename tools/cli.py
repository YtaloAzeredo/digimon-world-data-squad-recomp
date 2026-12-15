from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence

from tools.errors import DwdsError
from tools.paths import Paths

DESCRIPTION = (
    "Digimon World Data Squad nativo no macOS: prepara, gera, compila e executa o jogo "
    "a partir do seu disco."
)

COMMANDS: dict[str, Callable] = {}
HELP: dict[str, str] = {}
OPTIONS: dict[str, Callable[[argparse.ArgumentParser], None]] = {}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dwds", description=DESCRIPTION)
    commands = parser.add_subparsers(dest="command", metavar="comando")
    for name in COMMANDS:
        child = commands.add_parser(name, help=HELP.get(name), description=HELP.get(name))
        configure = OPTIONS.get(name)
        if configure:
            configure(child)
    return parser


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
    return int(result or 0)
