# digimon-world-data-squad-recomp

Port nativo do *Digimon World Data Squad* (PS2, `SLUS-215.98`) para macOS em
Apple Silicon, por recompilação estática. Estado e pendências:
`docs/STATUS.md`.

## Stack

- Linha de comando `dwds`: Python 3.9+, só biblioteca padrão. O código fica
  em `tools/` e os testes em `tests/` (`unittest`).
- Toolkit em `toolkit/` (C++20, CMake, Ninja, SDL2, `wgpu-native`): o
  recompilador (`recomp/`), o runtime (`runtime/`), o executável nativo
  (`host/`) e os scripts de geração (`scripts/`). É código do projeto,
  copiado do `ps2-web-recomp`; a origem e o que mudou estão em
  `toolkit/README.md`.
- Regras do jogo: os hooks em `src/hooks/` e os endereços em `config/`.
- Launcher: `launcher/macos/main.swift` (Swift/AppKit, um arquivo só),
  compilado pelo `./dwds build` com o `swiftc` das Command Line Tools em
  `build/launcher/dwds-launcher`. Ele só mostra a janela e devolve as
  escolhas em JSON; o resto (`tools/play.py`, `tools/launcher.py`,
  `tools/settings.py`) é Python com testes.
- Build do jogo para macOS: `CMakeLists.txt` da raiz, que liga o C++ gerado,
  o runtime e os hooks em `build/game/dwds_recomp`.
- Lint e formatação do Python: `ruff` (`ruff.toml`), que não olha `toolkit/`.

## Comandos

```sh
./dwds doctor                              # requisitos da máquina
./dwds install                             # verify + setup + regen --explore + build
./dwds build                               # build: compila o jogo e o launcher em build/
./dwds run                                 # rodar: ABRE O LAUNCHER E, DELE, O JOGO COM SOM
./dwds run --no-launcher -- --frames 600   # rodar sem launcher: ABRE A JANELA DO JOGO por 10 s
./dwds smoke                               # rodar sem janela, 3600 quadros
./dwds test                                # testes: Python, toolkit (ctest), launcher e smoke
python3 -m unittest discover -s tests -t . # só os testes do Python
ruff check .                               # lint
ruff format --check .                      # formatação (sem --check, corrige)
```

A imagem do disco vem de `--iso`, de `DWDS_ISO` ou do `.env`. Sem imagem, os
testes do Python que precisam do disco e o `smoke` são pulados e avisam.

## Regras do projeto

- Nada do jogo entra no git: imagem, executável, C++ gerado, quadros,
  estados, memory cards. Tudo que é gerado vai para `build/`, `save_data/` ou
  as pastas ignoradas de `toolkit/`. Endereços e hashes podem; bytes não.
- O projeto é independente: nada de submódulo nem de caminho para outro
  repositório. Os projetos de origem (o `ps2-web-recomp` e o port de
  referência, citados em `THIRD-PARTY-NOTICES.md`) são só leitura: nunca
  altere nada neles, nem numa cópia local. O que for preciso de lá é copiado
  para cá, com a origem anotada em `THIRD-PARTY-NOTICES.md`.
- O código de `toolkit/` e de `src/hooks/` é nosso: mude direto, com um teste
  que falhe antes (os do toolkit ficam em `toolkit/tests/` e rodam no
  `./dwds test`), e registre a causa em `docs/STATUS.md`. Os comentários que
  vieram com os arquivos copiados ficam; código novo segue sem comentários.
- Não edite o código gerado à mão.
- Avise antes de abrir qualquer janela: a do jogo e a do launcher
  (`./dwds run`, ou o `dwds-launcher` sem `--self-test`). Nenhum teste
  automático abre janela: o launcher é exercitado com `--self-test`, e o
  layout é conferido pelo PNG de `--self-test --snapshot ARQUIVO`. O que só
  uma pessoa pode confirmar (imagem, som, controle, jogar até um ponto) é
  dito como "não conferido", nunca como "funciona".
- Python compatível com 3.9 e sem dependência de terceiros.
- Erros esperados sobem como `DwdsError`; só `tools/cli.py` os captura. A
  única exceção é o `tools/play.py`: a recusa da imagem escolhida vira aviso
  na janela do launcher, e a falha ao guardar as escolhas vira aviso no
  terminal, sem impedir o jogo de abrir.
- O launcher em Swift compila sem avisos e não usa recurso recente da
  linguagem (o modo é fixado com `-swift-version 5`).
- Funções que chamam processos recebem `run` como parâmetro, para os testes
  não dependerem de processo real.
