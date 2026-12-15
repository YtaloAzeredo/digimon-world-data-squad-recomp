from __future__ import annotations

import hashlib
import shlex
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from tools.errors import DwdsError


class PatchError(DwdsError):
    pass


def fingerprint(head: str, patches: Sequence[Path]) -> str:
    digest = hashlib.sha256(head.encode("ascii"))
    for patch in patches:
        digest.update(b"\0" + patch.name.encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(patch.read_bytes()).digest())
    return digest.hexdigest()


def git(toolkit: Path, run: Callable, *arguments: str) -> subprocess.CompletedProcess:
    return run(["git", "-C", str(toolkit), *arguments], capture_output=True, text=True)


def checked(toolkit: Path, run: Callable, *arguments: str) -> str:
    done = git(toolkit, run, *arguments)
    if done.returncode != 0:
        command = " ".join(arguments)
        raise PatchError(f"git {command} falhou em {toolkit}: {done.stderr.strip()}")
    return done.stdout.strip()


def index_tree(toolkit: Path, run: Callable) -> str | None:
    done = git(toolkit, run, "write-tree")
    return done.stdout.strip() if done.returncode == 0 else None


def loose_edits(toolkit: Path, applied_tree: str | None, run: Callable) -> list[str]:
    unstaged = checked(toolkit, run, "diff", "--name-only").splitlines()
    untracked = checked(toolkit, run, "ls-files", "--others", "--exclude-standard").splitlines()
    if unstaged or untracked:
        return [*unstaged, *untracked]
    known = (applied_tree, checked(toolkit, run, "rev-parse", "HEAD^{tree}"))
    if index_tree(toolkit, run) in known:
        return []
    staged = checked(toolkit, run, "diff", "--cached", "--name-only").splitlines()
    return staged or ["índice do git"]


def refusal(toolkit: Path, found: Sequence[str]) -> str:
    where = shlex.quote(str(toolkit))
    names = ", ".join(found[:5])
    if len(found) > 5:
        names += f" e mais {len(found) - 5}"
    return (
        f"há mudança no toolkit que não está registrada como patch aplicado ({names}). "
        f"Se é uma edição sua, exporte com git -C {where} add -N . && git -C {where} diff > "
        "patches/toolkit/NNNN-descricao.patch e repita com --force. Se não há nada seu ali "
        "(por exemplo, a pasta build/ foi apagada e o registro do que foi aplicado se perdeu), "
        "rode ./dwds setup --force"
    )


def require_own_repository(toolkit: Path, run: Callable) -> None:
    top = git(toolkit, run, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != toolkit.resolve():
        raise PatchError(
            f"{toolkit} não é a raiz de um repositório git: o submódulo do toolkit não foi "
            "baixado; rode ./dwds setup"
        )


def reset(toolkit: Path, run: Callable) -> None:
    checked(toolkit, run, "reset", "-q", "--hard", "HEAD")
    checked(toolkit, run, "clean", "-fdq")


def restore(
    toolkit: Path, stamp: Path, force: bool = False, run: Callable = subprocess.run
) -> None:
    require_own_repository(toolkit, run)
    recorded = stamp.read_text().split() if stamp.is_file() else []
    if not force:
        found = loose_edits(toolkit, recorded[-1] if recorded else None, run)
        if found:
            raise PatchError(refusal(toolkit, found))
    stamp.unlink(missing_ok=True)
    reset(toolkit, run)


def apply_series(
    toolkit: Path,
    patches: Sequence[Path],
    stamp: Path,
    force: bool = False,
    run: Callable = subprocess.run,
) -> bool:
    require_own_repository(toolkit, run)
    wanted = fingerprint(checked(toolkit, run, "rev-parse", "HEAD"), patches)
    recorded = stamp.read_text().split() if stamp.is_file() else []
    if not force and recorded[:1] == [wanted] and index_tree(toolkit, run) == recorded[-1]:
        return False
    restore(toolkit, stamp, force, run)
    for patch in patches:
        done = git(toolkit, run, "apply", "--index", "--whitespace=nowarn", str(patch.resolve()))
        if done.returncode != 0:
            reset(toolkit, run)
            raise PatchError(f"o patch {patch.name} não aplica no toolkit: {done.stderr.strip()}")
    tree = checked(toolkit, run, "write-tree")
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(f"{wanted}\n{tree}\n")
    return True
