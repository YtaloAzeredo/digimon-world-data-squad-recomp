from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    root: Path

    @classmethod
    def discover(cls) -> Paths:
        return cls(Path(__file__).resolve().parent.parent)

    @property
    def toolkit(self) -> Path:
        return self.root.joinpath("thirdparty", "ps2-web-recomp")

    @property
    def port(self) -> Path:
        return self.root.joinpath("thirdparty", "dwds-port")

    @property
    def port_patch(self) -> Path:
        return self.root.joinpath("thirdparty", "dwds-port", "patches", "ps2recomp-dwds.patch")

    @property
    def port_entries(self) -> Path:
        return self.root.joinpath("thirdparty", "dwds-port", "config", "entries.txt")

    @property
    def port_probes(self) -> Path:
        return self.root.joinpath("thirdparty", "dwds-port", "config", "probes.txt")

    @property
    def own_patches(self) -> Path:
        return self.root.joinpath("patches", "toolkit")

    @property
    def own_entries(self) -> Path:
        return self.root.joinpath("config", "entries.txt")

    @property
    def env_file(self) -> Path:
        return self.root.joinpath(".env")

    @property
    def build(self) -> Path:
        return self.root.joinpath("build")

    @property
    def patch_stamp(self) -> Path:
        return self.root.joinpath("build", "toolkit-patches.stamp")

    @property
    def game_data(self) -> Path:
        return self.root.joinpath("build", "game-data")

    @property
    def disc_dir(self) -> Path:
        return self.root.joinpath("build", "game-data", "disc")

    @property
    def elf(self) -> Path:
        return self.root.joinpath("build", "game-data", "disc", "SLUS_215.98")

    @property
    def iso_link(self) -> Path:
        return self.root.joinpath("build", "game-data", "disc.iso")

    @property
    def entries(self) -> Path:
        return self.root.joinpath("build", "game-data", "entries.txt")

    @property
    def vu1(self) -> Path:
        return self.root.joinpath("build", "game-data", "vu1")

    @property
    def generated(self) -> Path:
        return self.root.joinpath("build", "generated")

    @property
    def game_build(self) -> Path:
        return self.root.joinpath("build", "game")

    @property
    def exe(self) -> Path:
        return self.root.joinpath("build", "game", "dwds_recomp")

    @property
    def toolkit_tests(self) -> Path:
        return self.root.joinpath("build", "toolkit-tests")

    @property
    def smoke_dir(self) -> Path:
        return self.root.joinpath("build", "smoke")

    @property
    def run_log(self) -> Path:
        return self.root.joinpath("build", "last-run.log")

    @property
    def run_logs(self) -> Path:
        return self.root.joinpath("build", "runs")

    @property
    def eerecomp(self) -> Path:
        return self.root.joinpath("thirdparty", "ps2-web-recomp", "build", "tools", "eerecomp")

    @property
    def vurecomp(self) -> Path:
        return self.root.joinpath("thirdparty", "ps2-web-recomp", "build", "tools", "vurecomp")

    @property
    def memcard(self) -> Path:
        return self.root.joinpath("save_data", "dwds.ps2")

    @property
    def states(self) -> Path:
        return self.root.joinpath("save_data", "states")
