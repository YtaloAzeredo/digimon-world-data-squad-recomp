from __future__ import annotations

import os
import subprocess
from pathlib import Path

from tools.paths import Paths

FILE_PROTOCOL = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "protocol.file.allow",
    "GIT_CONFIG_VALUE_0": "always",
}
SETUP_SCRIPT = """#!/usr/bin/env bash
here="$(cd "$(dirname "$0")/.." && pwd)"
[ -z "${DWDS_TEST_FAIL:-}" ] || exit 3
mkdir -p "$here/build/tools"
printf '%s\\n%s\\n' "$1" "${PATH%%:*}" > "$here/build/tools/ran"
"""
BASE = "linha 1\nlinha 2\nlinha 3\n"
PATCHED = "linha 1\nlinha 2\nlinha 3\nlinha do port\n"


def git_env() -> dict[str, str]:
    quiet = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    return {**os.environ, **FILE_PROTOCOL, **quiet}


def git(folder: Path, *arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(folder), *arguments],
        capture_output=True,
        text=True,
        check=True,
        env=git_env(),
    )
    return done.stdout.strip()


def commit(folder: Path, message: str) -> str:
    git(folder, "add", "-A")
    git(folder, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return git(folder, "rev-parse", "HEAD")


class World:
    def __init__(self, tmp: Path):
        self.upstream_toolkit = tmp / "upstream-toolkit"
        self.upstream_port = tmp / "upstream-port"
        self.project = tmp / "project"
        self.paths = Paths(self.project)
        self.first = self.make_toolkit()
        self.make_port()
        self.make_project()

    def make_toolkit(self) -> str:
        folder = self.upstream_toolkit
        (folder / "scripts").mkdir(parents=True)
        git(folder, "init", "-q", "-b", "main")
        (folder / "a.txt").write_text(BASE)
        (folder / ".gitignore").write_text("/games/\n/generated/\n/build/\n")
        (folder / "scripts" / "setup.sh").write_text(SETUP_SCRIPT)
        return commit(folder, "base")

    def make_port(self) -> None:
        folder = self.upstream_port
        (folder / "patches").mkdir(parents=True)
        (folder / "config").mkdir()
        (folder / "ps2recomp").mkdir()
        git(folder, "init", "-q", "-b", "main")
        (self.upstream_toolkit / "a.txt").write_text(PATCHED)
        patch = subprocess.run(
            ["git", "-C", str(self.upstream_toolkit), "diff"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        git(self.upstream_toolkit, "checkout", "--", ".")
        (folder / "patches" / "ps2recomp-dwds.patch").write_text(patch)
        (folder / "config" / "entries.txt").write_text("")
        (folder / "config" / "probes.txt").write_text("1c9420\n")
        git(folder, "add", "-A")
        git(folder, "update-index", "--add", "--cacheinfo", f"160000,{self.first},ps2recomp")
        commit(folder, "port")

    def make_project(self) -> None:
        folder = self.project
        (folder / "patches" / "toolkit").mkdir(parents=True)
        (folder / "patches" / "toolkit" / ".gitkeep").write_text("")
        git(folder, "init", "-q", "-b", "main")
        git(
            folder,
            "submodule",
            "add",
            "-q",
            str(self.upstream_toolkit),
            "thirdparty/ps2-web-recomp",
        )
        git(folder, "submodule", "add", "-q", str(self.upstream_port), "thirdparty/dwds-port")
        (folder / ".gitignore").write_text("build/\n")
        commit(folder, "scaffold")

    def publish_toolkit_commit(self) -> str:
        (self.upstream_toolkit / "novo-upstream.txt").write_text("commit novo\n")
        latest = commit(self.upstream_toolkit, "upstream")
        git(self.paths.toolkit, "fetch", "-q")
        return latest

    def pin_toolkit(self, revision: str) -> None:
        git(
            self.project,
            "update-index",
            "--cacheinfo",
            f"160000,{revision},thirdparty/ps2-web-recomp",
        )

    def toolkit_head(self) -> str:
        return git(self.paths.toolkit, "rev-parse", "HEAD")
