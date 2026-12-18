from __future__ import annotations

import plistlib
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tools.app_audit import audit
from tools.conversion import write_recipe
from tools.errors import DwdsError, require
from tools.identity import APP_NAME
from tools.launcher import compile_argv
from tools.paths import Paths
from tools.toolchain import MACOS_MINIMUM, ensure_llvm, ensure_sdl2

APP_VERSION = "0.1.0"
BUNDLE_ID = "io.github.ytaloazeredo.dwds-recomp"
LAUNCHER = "dwds-launcher"
GAME = "dwds-game"
TARGETS = ("dwds_game", "eerecomp", "vurecomp")
SYSTEM_FOLDERS = ("/usr/lib/", "/System/")
MINIMUM = re.compile(r"^\s*minos (\S+)", re.MULTILINE)
LIBRARY = re.compile(r"^\t(\S.*?) \(compatibility", re.MULTILINE)
FOLDER_REASON = "Para ler a imagem do jogo que você escolheu."
READ_ME = """{name} {version}

Projeto de fãs, não oficial, sem vínculo com Bandai Namco, Toei Animation ou
Sony. Nada do jogo vem neste app: é preciso ter a imagem (.iso) do
próprio disco de Digimon World Data Squad, versão americana (NTSC-U,
SLUS-215.98).

Precisa de um Mac com chip da Apple (M1 ou mais novo) e macOS {minimum} ou
mais novo.


INSTALAR

Arraste o {name} para a pasta Aplicativos, nesta mesma janela.


PRIMEIRA ABERTURA

O app não tem a assinatura paga da Apple, então o macOS bloqueia a primeira
abertura. Só é preciso liberar uma vez:

1. Abra o {name} em Aplicativos. O macOS avisa que não pôde verificá-lo.
   Feche o aviso, sem mover o app para o Lixo.
2. Abra Ajustes do Sistema, Privacidade e Segurança, e desça até Segurança.
3. Ao lado do aviso sobre o {name}, clique em "Abrir Mesmo Assim" e confirme.

No macOS 13 e 14 também dá para clicar no app com a tecla Control apertada e
escolher Abrir.


JOGAR

1. Em "Procurar…", escolha a imagem do seu disco.
2. Clique em "Jogar". Na primeira vez, o app processa os dados do jogo no seu
   Mac; isso leva de segundos a poucos minutos e não usa a internet.
3. As teclas estão no botão "Controles". Durante o jogo, a tecla Tab mostra e
   esconde essa lista.


ONDE FICAM OS SEUS DADOS

Em ~/Library/Application Support/dwds-recomp, inclusive o memory card
(save/dwds.ps2): o botão "Abrir pasta do save" leva até ele. Para ver o resto,
use "Abrir pasta de dados", no menu do app. Atualizar ou apagar o app não mexe
nessa pasta.


LICENÇAS

No menu do app, em "Licenças".
"""


class AppError(DwdsError):
    pass


def package_folder(paths: Paths) -> Path:
    return paths.app_build / "package"


def app_folder(paths: Paths) -> Path:
    return package_folder(paths) / f"{APP_NAME}.app"


def disk_image(paths: Paths) -> Path:
    return paths.app_build / f"{APP_NAME.replace(' ', '-')}-{APP_VERSION}.dmg"


def info_plist() -> dict:
    folders = ("DocumentsFolder", "DownloadsFolder", "DesktopFolder")
    volumes = ("RemovableVolumes", "NetworkVolumes")
    reasons = {f"NS{place}UsageDescription": FOLDER_REASON for place in (*folders, *volumes)}
    return {
        "CFBundleDevelopmentRegion": "pt-BR",
        "CFBundleDisplayName": APP_NAME,
        "CFBundleExecutable": LAUNCHER,
        "CFBundleIconFile": "AppIcon",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": APP_VERSION,
        "LSApplicationCategoryType": "public.app-category.games",
        "LSMinimumSystemVersion": MACOS_MINIMUM,
        "NSHighResolutionCapable": True,
        **reasons,
    }


def read_me() -> str:
    return READ_ME.format(name=APP_NAME, version=APP_VERSION, minimum=MACOS_MINIMUM)


@contextmanager
def mounted(image: Path, volume: Path, env: Mapping[str, str], run: Callable) -> Iterator[Path]:
    argv = ["hdiutil", "attach", "-quiet", "-readonly", "-nobrowse", "-noautoopen"]
    done = run([*argv, "-mountpoint", str(volume), str(image)], env=dict(env))
    if done.returncode != 0:
        raise AppError(f"o .dmg não abriu (código {done.returncode}): {image}")
    try:
        yield volume / f"{APP_NAME}.app" / "Contents"
    finally:
        run(["hdiutil", "detach", "-quiet", str(volume)], env=dict(env))


@dataclass(frozen=True)
class Packager:
    paths: Paths
    jobs: int
    env: Mapping[str, str]
    run: Callable

    @property
    def app(self) -> Path:
        return app_folder(self.paths)

    @property
    def contents(self) -> Path:
        return self.app / "Contents"

    @property
    def game_build(self) -> Path:
        return self.paths.app_build / "game"

    def step(self, what: str, argv: Sequence[str]) -> None:
        code = self.run(list(argv), env=dict(self.env)).returncode
        if code != 0:
            raise AppError(f"{what} (código {code})")

    def output(self, argv: Sequence[str]) -> str:
        done = self.run(list(argv), env=dict(self.env), capture_output=True, text=True)
        if done.returncode != 0:
            raise AppError(f"{argv[0]} falhou ao ler {argv[-1]} (código {done.returncode})")
        return done.stdout

    def build_programs(self, sdl2: Path) -> None:
        configure = ["cmake", "-S", str(self.paths.root), "-B", str(self.game_build), "-G", "Ninja"]
        configure += ["-DCMAKE_BUILD_TYPE=Release", "-DDWDS_APP=ON"]
        configure += ["-DCMAKE_CXX_COMPILER=clang++", "-DCMAKE_C_COMPILER=clang"]
        configure += ["-DCMAKE_OSX_ARCHITECTURES=arm64"]
        configure += [f"-DCMAKE_OSX_DEPLOYMENT_TARGET={MACOS_MINIMUM}"]
        configure += [f"-DSDL2_DIR={sdl2 / 'lib' / 'cmake' / 'SDL2'}"]
        self.step("a configuração do executável do app falhou", configure)
        build = ["cmake", "--build", str(self.game_build), "-j", str(self.jobs)]
        self.step("a compilação do executável do app falhou", [*build, "--target", *TARGETS])

    def install(self, source: Path, *where: str) -> None:
        target = self.contents.joinpath(*where)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o755)

    def add_programs(self, llvm: Path) -> None:
        self.install(self.game_build / "dwds_game", "MacOS", GAME)
        for name in ("eerecomp", "vurecomp"):
            self.install(self.game_build / "toolkit" / name, "Helpers", name)
        for name in ("clang", "ld64.lld"):
            self.install(llvm / "bin" / name, "Helpers", name)
        launcher = self.contents / "MacOS" / LAUNCHER
        self.step("o launcher não compilou", compile_argv(self.paths, launcher, MACOS_MINIMUM))
        launcher.chmod(0o755)

    def add_icon(self) -> None:
        folder = self.paths.app_build / "icon"
        shutil.rmtree(folder, ignore_errors=True)
        drawings = folder / "AppIcon.iconset"
        drawings.mkdir(parents=True)
        program = folder / "draw-icon"
        compile_icon = ["swiftc", "-swift-version", "5", "-O", "-o", str(program)]
        self.step("o desenho do ícone não compilou", [*compile_icon, str(self.paths.app_icon)])
        self.step("o desenho do ícone falhou", [str(program), str(drawings)])
        target = self.contents / "Resources" / "AppIcon.icns"
        argv = ["iconutil", "-c", "icns", "-o", str(target), str(drawings)]
        self.step("o ícone não foi montado", argv)

    def add_licenses(self, llvm: Path, sdl2: Path) -> None:
        folder = self.contents / "Resources" / "licenses"
        folder.mkdir(parents=True)
        toolkit = self.paths.toolkit
        texts = {
            "dwds-recomp.txt": self.paths.root / "LICENSE",
            "Avisos de terceiros.md": self.paths.root / "THIRD-PARTY-NOTICES.md",
            "ps2-web-recomp.txt": toolkit / "LICENSE",
            "Play.txt": toolkit / "runtime" / "src" / "ipu" / "NOTICE",
            "wgpu-native.txt": self.paths.licenses / "wgpu-native.txt",
            "SDL2.txt": sdl2 / "LICENSE.txt",
            "LLVM.txt": llvm / "LICENSE.txt",
        }
        for name, source in texts.items():
            shutil.copyfile(source, folder / name)

    def add_texts(self) -> None:
        (self.contents / "Info.plist").write_bytes(plistlib.dumps(info_plist()))
        package = package_folder(self.paths)
        (package / "LEIA-ME.txt").write_text(read_me(), encoding="utf-8")
        (package / "Aplicativos").symlink_to("/Applications")

    def programs(self) -> list[Path]:
        return sorted(
            file for name in ("MacOS", "Helpers") for file in (self.contents / name).iterdir()
        )

    def sign(self) -> None:
        argv = ["codesign", "--force", "--sign", "-", "--timestamp=none"]
        for program in self.programs():
            if program.name != LAUNCHER:
                name = f"{BUNDLE_ID}.{program.name}"
                self.step("a assinatura do app falhou", [*argv, "--identifier", name, str(program)])
        self.step("a assinatura do app falhou", [*argv, str(self.app)])
        verify = ["codesign", "--verify", "--deep", "--strict", str(self.app)]
        self.step("a assinatura do app não confere", verify)

    def system_problems(self) -> Iterator[str]:
        limit = tuple(int(part) for part in MACOS_MINIMUM.split("."))
        for program in self.programs():
            kinds = self.output(["lipo", "-archs", str(program)]).split()
            if kinds != ["arm64"]:
                yield f"{program.name} é para {' '.join(kinds)}, não só para arm64"
            minimums = MINIMUM.findall(self.output(["otool", "-l", str(program)]))
            if not minimums:
                yield f"{program.name} não diz o macOS mínimo"
            for minimum in minimums:
                if tuple(int(part) for part in minimum.split(".")) > limit:
                    yield f"{program.name} pede macOS {minimum}"
            for library in LIBRARY.findall(self.output(["otool", "-L", str(program)])):
                if not library.startswith(SYSTEM_FOLDERS):
                    yield f"{program.name} depende de {library}"

    def check(self) -> None:
        elf = self.paths.elf if self.paths.elf.is_file() else None
        private = (Path.home(), self.paths.root)
        problems = [*self.system_problems(), *audit(package_folder(self.paths), elf, private)]
        if problems:
            raise AppError("o pacote foi recusado:\n  " + "\n  ".join(problems))
        if elf is None:
            print(
                "a comparação com o executável do disco foi pulada: ele não está em build/ "
                "(rode ./dwds regen --explore)"
            )

    def make_image(self) -> Path:
        target = disk_image(self.paths)
        partial = target.with_name("parcial.dmg")
        partial.unlink(missing_ok=True)
        argv = ["hdiutil", "create", "-ov", "-quiet", "-format", "ULMO", "-fs", "HFS+"]
        argv += ["-volname", APP_NAME, "-srcfolder", str(package_folder(self.paths))]
        self.step("o .dmg não foi gerado", [*argv, str(partial)])
        try:
            self.verify_image(partial)
        except AppError:
            partial.unlink(missing_ok=True)
            raise
        return partial.rename(target)

    def verify_image(self, image: Path) -> None:
        volume = self.paths.app_build / "volume"
        volume.mkdir(parents=True, exist_ok=True)
        with mounted(image, volume, self.env, self.run) as contents:
            verify = ["codesign", "--verify", "--deep", "--strict", str(contents.parent)]
            self.step("a assinatura do app não confere dentro do .dmg", verify)


def run_app(
    paths: Paths, jobs: int, env: Mapping[str, str], run: Callable = subprocess.run
) -> Path:
    require(paths.gpu_library, "falta preparar o toolkit: rode ./dwds setup")
    disk_image(paths).unlink(missing_ok=True)
    packager = Packager(paths, jobs, env, run)
    print("== 1/5 preparando o LLVM e a SDL2 (só demora na primeira vez)", flush=True)
    llvm = ensure_llvm(paths, jobs, env, run)
    sdl2 = ensure_sdl2(paths, jobs, env, run)
    print("== 2/5 compilando o executável do app", flush=True)
    packager.build_programs(sdl2)
    print("== 3/5 montando o app", flush=True)
    shutil.rmtree(package_folder(paths), ignore_errors=True)
    (packager.contents / "MacOS").mkdir(parents=True)
    packager.add_programs(llvm)
    write_recipe(paths, packager.contents / "Resources" / "conversion")
    packager.add_icon()
    packager.add_licenses(llvm, sdl2)
    packager.add_texts()
    print("== 4/5 assinando e conferindo", flush=True)
    packager.sign()
    packager.check()
    print("== 5/5 gerando o .dmg", flush=True)
    return packager.make_image()
