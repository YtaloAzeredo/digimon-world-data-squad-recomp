from __future__ import annotations

from pathlib import Path


class DwdsError(Exception):
    pass


def require(path: Path, message: str) -> None:
    if not path.exists():
        raise DwdsError(message)
