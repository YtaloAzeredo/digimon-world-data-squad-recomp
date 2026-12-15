# Digimon World Data Squad — Recomp

Port nativo do *Digimon World Data Squad* (PlayStation 2, NTSC-U,
`SLUS-215.98`) para macOS em Apple Silicon, feito por recompilação estática.

> **Em construção.** Hoje o repositório tem só a base da linha de comando e
> os submódulos fixados. Os comandos que preparam, geram, compilam e executam
> o jogo ainda não existem. O andamento fica em [docs/STATUS.md](docs/STATUS.md).

## Para que serve

Jogar o *Digimon World Data Squad* no Mac como um programa nativo, sem
emulador, a partir do disco que você já tem.

Você precisa do seu próprio disco. Nada do jogo está neste repositório: nem a
imagem, nem o executável, nem o código gerado a partir dele.

## Como funciona

- **Recompilação estática.** O código do jogo (MIPS R5900) é traduzido para
  C++ antes do build, a partir da imagem do seu disco. Um runtime faz o papel
  do resto do console: sistema, som, vídeo, controle e memory card.
- **Toolkit.** O recompilador e o runtime vêm do
  [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp), incluído como
  submódulo em `thirdparty/ps2-web-recomp`. O vídeo é desenhado pela GPU
  (Metal no macOS).
- **Regras do jogo.** O patch do toolkit específico deste jogo, o widescreen
  e os endereços vêm do
  [port de referência para Linux e Windows](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp),
  incluído como submódulo em `thirdparty/dwds-port`.
- **O que é deste repositório.** A linha de comando `dwds`, o build para
  macOS, as correções de macOS (em `patches/toolkit/`) e os testes.

Os dois submódulos ficam fixados em commits conhecidos. Toda mudança no
toolkit existe como arquivo de patch, nunca como edição solta na árvore dele.

## Como rodar

### Requisitos

- macOS em Apple Silicon.
- Xcode Command Line Tools (`xcode-select --install`), que trazem `git`,
  `clang` e Python 3.9 ou mais novo.
- [Homebrew](https://brew.sh) e os pacotes:

  ```sh
  brew install cmake ninja bash sdl2
  ```

- Para desenvolver: `brew install ruff`.

### Instalação

```sh
git clone <url-do-repositório>
cd digimon-world-data-squad-recomp
git submodule update --init
```

Não use `--recursive`: o submódulo interno do port de referência não é
necessário.

### Configuração

A imagem do disco é indicada pela variável `DWDS_ISO`. Copie o exemplo e
preencha o caminho da sua `.iso`:

```sh
cp .env.example .env
```

O arquivo `.env` fica fora do git.

### Comandos

```sh
./dwds --help                              # ajuda da linha de comando
python3 -m unittest discover -s tests -t . # testes
ruff check . && ruff format --check .      # lint e formatação
```

## Créditos

- [snuri00/ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp): o
  recompilador e o runtime.
- [lorransouzaaguiar/Digimon-World-Data-Squad-Recomp](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp):
  o port deste jogo para Linux e Windows, de onde vêm o patch, os hooks e os
  endereços.

Os detalhes e as licenças estão em
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Aviso legal

Projeto de fãs, não oficial, sem vínculo com Bandai Namco, Toei Animation ou
Sony. *Digimon World Data Squad* e todos os nomes e artes relacionados
pertencem aos respectivos donos.

## Licença

O código deste repositório está sob a [licença MIT](LICENSE). Ela não cobre o
jogo: o C++ gerado a partir do seu disco fica na sua máquina e não deve ser
redistribuído.
