from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tools.errors import DwdsError, require
from tools.identity import APP_NAME
from tools.paths import Paths
from tools.regen import ensure_iso_link, seed_entries

ASPECTS = ("4:3", "16:9", "21:9")
SCALES = {480: 1, 720: 2, 1080: 3, 1440: 4, 2160: 5}
DEFAULT_ASPECT = "16:9"
DEFAULT_RES = 1080
MAX_VOLUME = 100
CARD_BYTES = 8_650_752
OVERRIDABLE = {
    "PS2_TITLE_STATS": "1",
    "PS2_QUIT_KEYS": "ctrl+q",
    "PS2_QUIT_PAD": "select+start",
    "PS2_HELP_KEY": "tab",
}

LEARNED = re.compile(r"^\[learn\] (\d+) entry points and (\d+) VU1 programs", re.MULTILINE)
SPEED = re.compile(r"^\[speed\] ([\d.]+) fps(?:.*vu1 interpreted (\d+)/s)?", re.MULTILINE)
HALTED = re.compile(r"^\[ee\] halted: (.+)$", re.MULTILINE)
NOT_SAVED = re.compile(r"^\[mc\] not saved: ", re.MULTILINE)
REDUCED = re.compile(
    r"^\[gpu\] PS2_SCALE=\S+ is more than this adapter can hold; using (\d+)", re.MULTILINE
)


@dataclass(frozen=True)
class SpeedSummary:
    samples: int
    mean_fps: float
    min_fps: float
    max_vu1_interpreted: int


def window_size(aspect: str, res: int) -> tuple[int, int]:
    if aspect not in ASPECTS:
        raise DwdsError(f"proporção {aspect} não suportada: use {', '.join(ASPECTS)}")
    if res not in SCALES:
        choices = ", ".join(str(choice) for choice in SCALES)
        raise DwdsError(f"resolução {res} não suportada: use {choices}")
    wide, tall = (int(part) for part in aspect.split(":"))
    height = res * 2 if res < 1080 else res
    return round(height * wide / tall), height


def run_env(
    paths: Paths, aspect: str, res: int, volume: int, base: Mapping[str, str]
) -> dict[str, str]:
    width, height = window_size(aspect, res)
    if not 0 <= volume <= MAX_VOLUME:
        raise DwdsError(f"volume {volume} não suportado: use de 0 a {MAX_VOLUME}")
    env = dict(base)
    env["PS2_VOLUME"] = str(volume)
    env["PS2_ASPECT"] = aspect
    env["PS2_SCALE"] = str(SCALES[res])
    env["PS2_WINDOW_SIZE"] = f"{width}x{height}"
    env["PS2_WINDOW_TITLE"] = APP_NAME
    env["PS2_STATE_DIR"] = str(paths.states)
    for name, value in OVERRIDABLE.items():
        env.setdefault(name, value)
    return env


def run_argv(paths: Paths, fullscreen: bool, extra: Sequence[str]) -> list[str]:
    argv = [str(paths.exe), str(paths.elf), "--disc", str(paths.iso_link)]
    argv += ["--window", "--memcard", str(paths.memcard)]
    if fullscreen:
        argv.append("--fullscreen")
    return [*argv, *extra]


def prepare_learning(paths: Paths, iso: Path) -> None:
    ensure_iso_link(paths, iso)
    seed_entries(paths)
    paths.vu1.mkdir(parents=True, exist_ok=True)


def learn_summary(log_text: str) -> tuple[int, int] | None:
    found = LEARNED.search(log_text)
    return (int(found.group(1)), int(found.group(2))) if found else None


def speed_summary(log_text: str) -> SpeedSummary | None:
    samples = SPEED.findall(log_text)
    if not samples:
        return None
    rates = [float(rate) for rate, _ in samples]
    interpreted = max(int(count or 0) for _, count in samples)
    return SpeedSummary(len(rates), sum(rates) / len(rates), min(rates), interpreted)


def stop_reason(log_text: str) -> str | None:
    found = HALTED.search(log_text)
    return found.group(1).strip() if found else None


def reduced_resolution(log_text: str) -> int | None:
    found = REDUCED.search(log_text)
    if not found:
        return None
    lines = {scale: res for res, scale in SCALES.items()}
    return lines.get(int(found.group(1)))


def check_card(card: Path) -> None:
    if card.is_file() and card.stat().st_size not in (0, CARD_BYTES):
        raise DwdsError(
            f"{card} não é um memory card de 8 MB ({CARD_BYTES} bytes), o único tamanho que o "
            "jogo aceita: troque ou tire esse arquivo"
        )


def report(paths: Paths, log_text: str) -> None:
    reduced = reduced_resolution(log_text)
    if reduced:
        print(
            f"a placa de vídeo não comporta a resolução pedida: o jogo usou {reduced} linhas; "
            "escolha essa ou uma menor para não ver este aviso"
        )
    speed = speed_summary(log_text)
    if speed:
        line = (
            f"velocidade: média {speed.mean_fps:.1f} fps, mínima {speed.min_fps:.1f} fps "
            f"em {speed.samples} medidas"
        )
        if speed.max_vu1_interpreted:
            line += f"; VU1 interpretado, até {speed.max_vu1_interpreted} chamadas por segundo"
        print(line)
    reason = stop_reason(log_text)
    if reason:
        print(f"parada: {reason}")
    if NOT_SAVED.search(log_text):
        print(
            "o último save não foi gravado: o jogo foi fechado no meio da gravação ou faltou "
            "espaço em disco; o cartão anterior foi mantido"
        )
    learned = learn_summary(log_text)
    if learned:
        print(
            f"o jogo passou por {learned[0]} endereço(s) e {learned[1]} programa(s) de VU1 que este "
            "build não tinha; para traduzi-los: ./dwds regen && ./dwds build"
        )
    print(f"log em {paths.run_log}; os das execuções anteriores ficam em {paths.run_logs}")


def keep_previous_log(paths: Paths) -> None:
    log = paths.run_log
    if not log.is_file():
        return
    stamp = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(log.stat().st_mtime))
    paths.run_logs.mkdir(parents=True, exist_ok=True)
    target = paths.run_logs / f"{stamp}.log"
    copy = 2
    while target.exists():
        target = paths.run_logs / f"{stamp}-{copy}.log"
        copy += 1
    log.replace(target)


def run_game(
    paths: Paths,
    iso: Path,
    aspect: str,
    res: int,
    fullscreen: bool,
    volume: int,
    extra: Sequence[str],
    env: Mapping[str, str],
    run: Callable = subprocess.run,
) -> int:
    require(paths.exe, "falta compilar o jogo: rode ./dwds build")
    require(paths.elf, "falta gerar o código do jogo: rode ./dwds regen --explore")
    game_env = run_env(paths, aspect, res, volume, env)
    check_card(paths.memcard)
    prepare_learning(paths, iso)
    paths.states.mkdir(parents=True, exist_ok=True)
    paths.run_log.parent.mkdir(parents=True, exist_ok=True)
    keep_previous_log(paths)
    argv = run_argv(paths, fullscreen, extra)
    with paths.run_log.open("w") as output:
        try:
            code = run(argv, stdout=output, stderr=subprocess.STDOUT, env=game_env).returncode
        except KeyboardInterrupt:
            code = 130
    report(paths, paths.run_log.read_text(errors="replace"))
    return code
