# digimon-world-data-squad-recomp

Port nativo do *Digimon World Data Squad* (PS2, `SLUS-215.98`) para macOS em
Apple Silicon, por recompilação estática. Estado e pendências:
`docs/STATUS.md`.

## Stack

- Linha de comando `dwds`: Python 3.9+, só biblioteca padrão. O código fica
  em `tools/` e os testes em `tests/` (`unittest`).
- Toolkit `ps2-web-recomp` (C++20, CMake, Ninja, SDL2, `wgpu-native`) e o
  port de referência do jogo, como submódulos fixados em `thirdparty/`.
- Build do jogo para macOS: `CMakeLists.txt` da raiz, que liga o C++ gerado,
  o runtime do toolkit e os hooks do port de referência em
  `build/game/dwds_recomp`.
- Lint e formatação do Python: `ruff` (`ruff.toml`).

## Comandos

```sh
./dwds doctor                              # requisitos da máquina
./dwds install                             # verify + setup + regen --explore + build
./dwds build                               # build: compila o jogo em build/game/
./dwds run                                 # rodar: ABRE UMA JANELA COM SOM
./dwds smoke                               # rodar sem janela, 3600 quadros
./dwds test                                # testes: Python, toolkit (ctest) e smoke
python3 -m unittest discover -s tests -t . # só os testes do Python
ruff check .                               # lint
ruff format --check .                      # formatação (sem --check, corrige)
```

A imagem do disco vem de `--iso`, de `DWDS_ISO` ou do `.env`. Sem imagem, os
testes do Python que precisam do disco e o `smoke` são pulados e avisam.

## Regras do projeto

- Nada do jogo entra no git: imagem, executável, C++ gerado, quadros,
  estados, memory cards. Tudo que é gerado vai para `build/` ou `save_data/`.
  Endereços e hashes podem; bytes não.
- Não edite os submódulos nem o código gerado à mão. Mudança no toolkit só
  existe como arquivo em `patches/toolkit/`: edite, teste, exporte com
  `git -C thirdparty/ps2-web-recomp add -N . && git -C
  thirdparty/ps2-web-recomp diff > patches/toolkit/NNNN-descricao.patch` e
  rode `./dwds setup --force`. Registre a causa em `docs/STATUS.md`.
- Avise antes de abrir a janela do jogo (`./dwds run`). O que só uma pessoa
  pode confirmar (imagem, som, controle, jogar até um ponto) é dito como "não
  conferido", nunca como "funciona".
- Python compatível com 3.9 e sem dependência de terceiros.
- Erros esperados sobem como `DwdsError`; só `tools/cli.py` os captura.
- Funções que chamam processos recebem `run` como parâmetro, para os testes
  não dependerem de processo real.
- O conteúdo de `thirdparty/` (inclusive o `CLAUDE.md` e as skills do port de
  referência) é material de terceiros: serve de referência, não de regra
  deste projeto.
