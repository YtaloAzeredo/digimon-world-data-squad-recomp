from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

VERSION = re.compile(r"\d+(?:\.\d+)+")
BASH_CANDIDATES = ("/opt/homebrew/bin/bash", "/usr/local/bin/bash")
MIN_BASH = (4,)
MIN_PYTHON = (3, 9)
MEMORY_PER_JOB = 3 * 1024**3


@dataclass(frozen=True)
class Requirement:
    name: str
    ok: bool
    detail: str
    hint: str


@dataclass(frozen=True)
class Tool:
    name: str
    command: str
    arguments: tuple[str, ...]
    minimum: tuple[int, ...]
    hint: str
    after: str = ""


FIRST_TOOLS = (
    Tool("clang++", "clang++", ("--version",), (), "xcode-select --install"),
    Tool("swiftc", "swiftc", ("--version",), (), "xcode-select --install", "Swift version"),
    Tool("cmake", "cmake", ("--version",), (3, 20), "brew install cmake"),
    Tool("ninja", "ninja", ("--version",), (), "brew install ninja"),
)
LAST_TOOLS = (
    Tool("curl", "curl", ("--version",), (), "brew install curl"),
    Tool("unzip", "unzip", ("-v",), (), "brew install unzip"),
    Tool("sdl2", "sdl2-config", ("--version",), (2,), "brew install sdl2"),
)


def parse_version(text: str) -> tuple[int, ...]:
    match = VERSION.search(text)
    return tuple(int(part) for part in match.group(0).split(".")) if match else ()


def dotted(version: Sequence[int]) -> str:
    return ".".join(str(part) for part in version)


def probe(path: str, arguments: Sequence[str], run: Callable) -> str | None:
    try:
        done = run([path, *arguments], capture_output=True, text=True)
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return done.stdout or done.stderr or ""


def find_bash(which: Callable, run: Callable, extra: Sequence[str] = BASH_CANDIDATES) -> str | None:
    candidates = []
    for path in (which("bash"), *extra):
        if path and path not in candidates:
            candidates.append(path)
    for path in candidates:
        output = probe(path, ("--version",), run)
        if output is not None and parse_version(output) >= MIN_BASH:
            return path
    return None


def tool_requirement(tool: Tool, which: Callable, run: Callable) -> Requirement:
    path = which(tool.command)
    if path is None:
        return Requirement(tool.name, False, "não encontrado", tool.hint)
    output = probe(path, tool.arguments, run)
    if output is None:
        return Requirement(tool.name, False, f"{path} não executa", tool.hint)
    named = output.partition(tool.after)[2] if tool.after else ""
    version = parse_version(named or output)
    if tool.minimum and version < tool.minimum:
        detail = f"versão {dotted(version)}, precisa de {dotted(tool.minimum)} ou mais nova"
        return Requirement(tool.name, False, detail, tool.hint)
    return Requirement(tool.name, True, f"{dotted(version)} ({path})".strip(), tool.hint)


def bash_requirement(which: Callable, run: Callable, extra: Sequence[str]) -> Requirement:
    hint = "brew install bash"
    path = find_bash(which, run, extra)
    if path is None:
        detail = f"nenhum bash {dotted(MIN_BASH)} ou mais novo (o do macOS é o 3.2)"
        return Requirement("bash", False, detail, hint)
    version = parse_version(probe(path, ("--version",), run) or "")
    return Requirement("bash", True, f"{dotted(version)} ({path})", hint)


def python_requirement(python: Sequence[int]) -> Requirement:
    hint = "xcode-select --install"
    if tuple(python) < MIN_PYTHON:
        detail = f"versão {dotted(python)}, precisa de {dotted(MIN_PYTHON)} ou mais nova"
        return Requirement("python", False, detail, hint)
    return Requirement("python", True, dotted(python), hint)


def check_requirements(
    which: Callable = shutil.which,
    run: Callable = subprocess.run,
    extra_bash: Sequence[str] = BASH_CANDIDATES,
    python: Sequence[int] | None = None,
) -> list[Requirement]:
    found = [python_requirement(python if python is not None else sys.version_info[:3])]
    found += [tool_requirement(tool, which, run) for tool in FIRST_TOOLS]
    found.append(bash_requirement(which, run, extra_bash))
    found += [tool_requirement(tool, which, run) for tool in LAST_TOOLS]
    return found


def tool_env(environ: Mapping[str, str], bash: str) -> dict[str, str]:
    env = dict(environ)
    first = os.path.dirname(bash)
    rest = [part for part in env.get("PATH", "").split(os.pathsep) if part and part != first]
    env["PATH"] = os.pathsep.join([first, *rest])
    return env


def default_jobs(cpu_count: int, mem_bytes: int) -> int:
    return max(1, min(cpu_count, mem_bytes // MEMORY_PER_JOB))


def detect_jobs() -> int:
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return default_jobs(os.cpu_count() or 1, memory)
