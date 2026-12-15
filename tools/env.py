from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from tools.errors import DwdsError

ISO_VARIABLE = "DWDS_ISO"


def parse_env_file(text: str) -> dict[str, str]:
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def configured_iso(
    cli_value: str | None, environ: Mapping[str, str], env_file: Path
) -> Path | None:
    if cli_value:
        return Path(cli_value).expanduser()
    if environ.get(ISO_VARIABLE):
        return Path(environ[ISO_VARIABLE]).expanduser()
    if not env_file.is_file():
        return None
    value = parse_env_file(env_file.read_text(encoding="utf-8")).get(ISO_VARIABLE)
    if not value:
        return None
    return env_file.parent / Path(value).expanduser()


def resolve_iso(cli_value: str | None, environ: Mapping[str, str], env_file: Path) -> Path:
    candidate = configured_iso(cli_value, environ, env_file)
    if candidate is None:
        raise DwdsError(
            "imagem do disco não indicada: use --iso CAMINHO ou defina DWDS_ISO "
            "(no ambiente ou no arquivo .env)"
        )
    image = Path(os.path.abspath(candidate))
    if not image.is_file():
        raise DwdsError(f"imagem do disco não encontrada: {image}")
    return image
