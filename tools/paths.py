from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    root: Path

    @classmethod
    def discover(cls) -> Paths:
        return cls(Path(__file__).resolve().parent.parent)
