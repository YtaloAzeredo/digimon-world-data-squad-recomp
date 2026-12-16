from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass
from pathlib import Path

from tools.run_cmd import ASPECTS, DEFAULT_ASPECT, DEFAULT_RES, MAX_VOLUME, SCALES


@dataclass(frozen=True)
class Settings:
    res: int = DEFAULT_RES
    aspect: str = DEFAULT_ASPECT
    fullscreen: bool = False
    volume: int = MAX_VOLUME


def whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def valid(field: str, value: object) -> bool:
    if field == "res":
        return whole(value) and value in SCALES
    if field == "aspect":
        return isinstance(value, str) and value in ASPECTS
    if field == "fullscreen":
        return isinstance(value, bool)
    return whole(value) and 0 <= value <= MAX_VOLUME


def from_mapping(data: object) -> Settings:
    if not isinstance(data, dict):
        return Settings()
    names = [field.name for field in dataclasses.fields(Settings)]
    return Settings(**{name: data[name] for name in names if valid(name, data.get(name))})


def load_settings(path: Path) -> Settings:
    try:
        return from_mapping(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Settings()


def save_settings(path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dataclasses.asdict(settings), indent=2) + "\n", encoding="utf-8")


def overridden(
    settings: Settings,
    res: int | None = None,
    aspect: str | None = None,
    fullscreen: bool | None = None,
    volume: int | None = None,
) -> Settings:
    given = {"res": res, "aspect": aspect, "fullscreen": fullscreen, "volume": volume}
    return dataclasses.replace(settings, **{k: v for k, v in given.items() if v is not None})
