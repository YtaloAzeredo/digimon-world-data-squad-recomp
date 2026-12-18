from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from tools.errors import require
from tools.paths import Paths
from tools.ppm import ppm_to_png
from tools.regen import ensure_iso_link

FRAMES = 3600
EVERY = 300
HALT = "[ee] halted: "
LIMIT = "frame limit reached"
FAULTS = ("missing code", "[sys] unhandled syscall", "[iop] missing")


def script_argv(
    exe: Path, elf: Path, disc: Path, folder: Path, frames: int = FRAMES, every: int = EVERY
) -> list[str]:
    argv = [str(exe), str(elf), "--disc", str(disc)]
    argv += ["--memcard", str(folder / "smoke.ps2"), "--frames", str(frames)]
    argv += ["--press", "300:start"]
    for frame in range(600, frames, 300):
        argv += ["--press", f"{frame}:cross"]
    return [*argv, "--frames-dir", str(folder / "frames"), "--frame-every", str(every)]


def smoke_argv(paths: Paths, frames: int = FRAMES, every: int = EVERY) -> list[str]:
    return script_argv(paths.exe, paths.elf, paths.iso_link, paths.smoke_dir, frames, every)


def frame_hashes(folder: Path) -> dict[str, str]:
    return {
        frame.stem: hashlib.sha1(frame.read_bytes()).hexdigest()
        for frame in sorted(folder.glob("frame_*.ppm"))
    }


def evaluate(
    log_text: str, hashes: Sequence[str], frames: int = FRAMES, every: int = EVERY
) -> list[str]:
    lines = log_text.splitlines()
    problems = []
    reasons = [line[len(HALT) :] for line in lines if line.startswith(HALT)]
    if LIMIT not in reasons:
        reason = reasons[0] if reasons else "o log não tem linha de parada"
        problems.append(f"o jogo não chegou ao limite de quadros (frame limit reached): {reason}")
    for fault in FAULTS:
        for line in dict.fromkeys(line for line in lines if fault in line):
            problems.append(f"o log acusa {fault}: {line.strip()}")
    expected = frames // every - 1
    if len(hashes) < expected:
        problems.append(f"só {len(hashes)} quadros capturados, eram esperados ao menos {expected}")
    elif len(set(hashes)) == 1:
        problems.append("todos os quadros capturados são iguais: a imagem não mudou")
    return problems


def run_smoke(
    paths: Paths,
    iso: Path,
    env: Mapping[str, str],
    frames: int = FRAMES,
    run: Callable = subprocess.run,
) -> int:
    require(paths.exe, "falta compilar o jogo: rode ./dwds build")
    require(paths.elf, "falta gerar o código do jogo: rode ./dwds regen --explore")
    ensure_iso_link(paths, iso)
    shutil.rmtree(paths.smoke_dir, ignore_errors=True)
    frames_dir = paths.smoke_dir / "frames"
    frames_dir.mkdir(parents=True)
    log = paths.smoke_dir / "smoke.log"
    with log.open("w") as output:
        run(
            smoke_argv(paths, frames),
            stdout=output,
            stderr=subprocess.STDOUT,
            env=dict(env),
            cwd=str(paths.smoke_dir),
        )
    captured = sorted(frames_dir.glob("frame_*.ppm"))
    hashes = frame_hashes(frames_dir)
    problems = evaluate(log.read_text(errors="replace"), list(hashes.values()), frames)
    pictures = paths.smoke_dir / "png"
    for frame in captured:
        ppm_to_png(frame, pictures / f"{frame.stem}.png")
    if problems:
        for problem in problems:
            print(f"smoke: {problem}")
        print(f"smoke falhou; log em {log}")
        return 1
    print(f"smoke ok: {len(captured)} quadros em {pictures}")
    return 0
