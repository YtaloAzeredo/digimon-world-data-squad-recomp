from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tools import disc, launcher, run_cmd
from tools.env import ISO_VARIABLE, configured_iso, resolve_iso, write_iso
from tools.errors import DwdsError, require
from tools.paths import Paths
from tools.settings import Settings, load_settings, overridden, save_settings

PICK = "Escolha a imagem do jogo em “Procurar…”."
MISSING = "Arquivo não encontrado. Escolha a imagem do jogo em “Procurar…”."
WRONG = "Este arquivo não é o disco suportado (SLUS-215.98, NTSC-U). Escolha outro em “Procurar…”."
UNREADABLE = "Não foi possível ler este arquivo. Escolha outro em “Procurar…”."


@dataclass(frozen=True)
class Request:
    iso: str | None = None
    res: int | None = None
    aspect: str | None = None
    fullscreen: bool | None = None
    volume: int | None = None
    launcher: bool = True
    extra: Sequence[str] = ()


@dataclass(frozen=True)
class Refusal:
    notice: str
    detail: str


def refusal(image: Path | None, verify: Callable) -> Refusal | None:
    if image is None:
        return Refusal(PICK, "nenhuma imagem do disco foi escolhida")
    try:
        if not image.is_file():
            return Refusal(MISSING, f"imagem do disco não encontrada: {image}")
        verify(image)
    except disc.DiscError as error:
        return Refusal(WRONG, str(error))
    except OSError as error:
        return Refusal(UNREADABLE, f"{error.strerror or error}: {image}")
    return None


def remember(target: Path, write: Callable, value: object) -> bool:
    try:
        write(target, value)
    except (DwdsError, OSError) as error:
        print(f"aviso: não foi possível guardar a escolha em {target}: {error}")
        return False
    return True


def start(
    paths: Paths,
    image: Path,
    settings: Settings,
    extra: Sequence[str],
    env: Mapping[str, str],
    game: Callable,
) -> int:
    mode = "tela cheia" if settings.fullscreen else "janela"
    print(
        f"abrindo o jogo: {settings.res} linhas, {settings.aspect}, {mode}, "
        f"volume {settings.volume}%",
        flush=True,
    )
    return game(
        paths,
        image,
        settings.aspect,
        settings.res,
        settings.fullscreen,
        settings.volume,
        list(extra),
        env,
    )


def play(
    paths: Paths,
    request: Request,
    env: Mapping[str, str],
    ask: Callable = launcher.ask,
    verify: Callable = disc.verify,
    game: Callable = run_cmd.run_game,
) -> int:
    require(paths.exe, "falta compilar o jogo: rode ./dwds build")
    require(paths.elf, "falta gerar o código do jogo: rode ./dwds regen --explore")
    saved = load_settings(paths.settings)
    settings = overridden(saved, request.res, request.aspect, request.fullscreen, request.volume)
    if not request.launcher:
        image = resolve_iso(request.iso, env, paths.env_file)
        verify(image)
        return start(paths, image, settings, request.extra, env, game)
    require(paths.launcher, "falta compilar o launcher: rode ./dwds build")
    candidate = configured_iso(request.iso, env, paths.env_file)
    configured = Path(os.path.abspath(candidate)) if candidate else None
    image = configured
    refused = refusal(image, verify) if image else None
    while True:
        if refused:
            print(f"imagem recusada: {refused.detail}", flush=True)
        choice = ask(paths, settings, image, refused.notice if refused else None)
        if choice is None:
            print("launcher fechado sem jogar: nada foi aberto")
            return 0
        settings, image = choice.settings, choice.iso
        refused = refusal(image, verify)
        if refused is None:
            break
    remember(paths.settings, save_settings, settings)
    if image != configured and remember(paths.env_file, write_iso, image):
        print(f"imagem do jogo gravada em {paths.env_file}")
        if env.get(ISO_VARIABLE):
            print(
                f"aviso: a variável {ISO_VARIABLE} do ambiente tem prioridade sobre o arquivo "
                ".env e volta a valer na próxima execução"
            )
    return start(paths, image, settings, request.extra, env, game)
