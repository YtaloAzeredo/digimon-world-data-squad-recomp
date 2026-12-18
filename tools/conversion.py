from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from tools.disc import ELF_NAME, ELF_SHA1, EXPECTED_BOOT
from tools.paths import Paths
from tools.toolchain import LLVM, MACOS_MINIMUM

SPACE_NEEDED = 200 * 1024 * 1024


def compile_flags() -> list[str]:
    return [
        "-x",
        "c++",
        "--no-default-config",
        "-target",
        f"arm64-apple-macos{MACOS_MINIMUM}",
        "-std=gnu++20",
        "-O3",
        "-DNDEBUG",
        "-DPS2_GPU",
        "-nostdinc",
        "-nostdinc++",
        "-fno-stack-protector",
        "-fno-exceptions",
        "-fno-rtti",
        "-w",
    ]


def link_flags() -> list[str]:
    return [
        "-dylib",
        "-arch",
        "arm64",
        "-platform_version",
        "macos",
        MACOS_MINIMUM,
        MACOS_MINIMUM,
        "-undefined",
        "dynamic_lookup",
        "-install_name",
        "@rpath/libgame.dylib",
    ]


def files_under(folder: Path) -> list[Path]:
    return sorted(
        file for file in folder.rglob("*") if file.is_file() and not file.name.startswith(".")
    )


def listings(paths: Paths) -> list[Path]:
    return [paths.known_entries, paths.probes, paths.vu_programs]


def fingerprint(paths: Paths) -> str:
    sources = files_under(paths.toolkit / "recomp")
    sources += files_under(paths.toolkit / "runtime" / "include")
    sources += files_under(paths.conversion)
    sources += listings(paths)
    digest = hashlib.sha256()
    digest.update(json.dumps([LLVM.version, compile_flags(), link_flags()]).encode("utf-8"))
    for source in sources:
        content = source.read_bytes()
        name = source.relative_to(paths.root).as_posix()
        digest.update(f"\n{name}\n{len(content)}\n".encode())
        digest.update(content)
    return digest.hexdigest()[:16]


def write_recipe(paths: Paths, target: Path) -> None:
    ignore = shutil.ignore_patterns(".*")
    shutil.copytree(paths.conversion, target, ignore=ignore, dirs_exist_ok=True)
    headers = paths.toolkit / "runtime" / "include"
    shutil.copytree(headers, target / "runtime", ignore=ignore, dirs_exist_ok=True)
    for listing in listings(paths):
        shutil.copyfile(listing, target / listing.name)
    recipe = {
        "fingerprint": fingerprint(paths),
        "compile": compile_flags(),
        "link": link_flags(),
        "space": SPACE_NEEDED,
        "disc": {"name": ELF_NAME, "boot": EXPECTED_BOOT, "sha1": ELF_SHA1},
    }
    (target / "recipe.json").write_text(json.dumps(recipe, indent=2) + "\n", encoding="utf-8")
